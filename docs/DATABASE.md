# Database design

Part 5 defines the persistence contract. It deliberately contains no runtime database implementation; that begins only after this design is approved.

## Model and rationale

The authoritative machine-readable definition is `docs/database-schema.json`. SQLite stores five application tables:

- `users` stores a stable identity, unique username, opaque password hash, and timestamps. The MVP seeds only `user`, but nothing in the schema prevents adding users later.
- `boards` has a unique `user_id`, which enforces at most one board per user. Startup creates the required board when it creates the MVP user's data, giving every initialized user exactly one board.
- `board_columns` belongs to a board. A position check restricts positions to `0..4`, and `(board_id, position)` is unique. The application exposes rename only and maintains exactly five rows at positions `0..4`.
- `cards` belongs to a column and uses a non-negative integer position. `(column_id, position)` is unique, while the application keeps positions contiguous after every mutation. `updated_at` is the card's date of update.
- `chat_messages` belongs directly to a user. `(user_id, sequence)` provides stable per-user ordering independently of timestamp precision.

All public identifiers are application-generated UUID v4 strings. They remain stable when cards move. Text limits match the existing frontend: column titles are 28 characters, card titles are 80, and card details are 280. Foreign keys cascade on owner deletion and restrict primary-key updates. SQLite foreign-key enforcement must be enabled on every connection.

There are no redundant non-unique indexes in version 1. The unique indexes created for username, one-board ownership, column/card position, and chat sequence cover every ordered or ownership lookup used by the MVP. Primary keys cover direct record lookup.

## Ownership

Authentication resolves the signed cookie to a `users` row by username. APIs never accept a user ID as authority.

Board and message ownership is checked with `boards.user_id = authenticated_user.id` and `chat_messages.user_id = authenticated_user.id`. Column ownership follows `board_columns -> boards -> users`; card ownership follows `cards -> board_columns -> boards -> users`. Every read, update, and delete uses that complete join, so knowing another record's UUID is insufficient to access it.

## Creation, versioning, and seed lifecycle

The configured path is `DATABASE_PATH`, defaulting locally to `data/flowboard.db`. Compose sets it to `/data/flowboard.db`, and the named `flowboard-data` volume mounts `/data`. Rebuilding or recreating the container therefore preserves the database; removing the named volume is the explicit destructive reset.

`PRAGMA user_version` is the schema-version mechanism, initially `1`. A migration framework is unnecessary for this MVP:

1. Open the configured file, creating its parent directory and file when missing, then enable `PRAGMA foreign_keys = ON` for the connection.
2. If `user_version` is `0` and no application tables exist, start one transaction, create all tables, seed data, set `user_version = 1`, and commit.
3. If version `1` exists, validate the expected structural and domain invariants and use it without reseeding an existing board.
4. If version `0` has application tables, or any unsupported nonzero version is present, fail startup without modifying data.

Within the creation transaction, insert the MVP `user` with a freshly generated password hash only if that username is absent. If that user has no board, create the board, all five columns, and the ten current demo cards as one atomic seed. If the board already exists, do not add, restore, rename, or move any columns or cards. This makes repeated startup idempotent and preserves user changes. A crash cannot leave a partly seeded board because schema creation and the seed commit together.

Password hashing and verification belong to the authentication implementation, not to the schema. The database stores only the opaque encoded hash; plaintext credentials are never stored.

## Ordering and transactions

Every write uses an explicit transaction. Reads use `ORDER BY board_columns.position`, `cards.position`, or `chat_messages.sequence`; row insertion order is never relied upon.

Card create appends at the current card count. Edit changes only supplied content fields and `updated_at`. Delete removes the card and compacts that column. Same-column reorder removes the card from its old in-memory list and inserts it at the validated target index. Cross-column move removes it from the source list and inserts it into the target list. A target position may range from zero through the destination length after removal; omitting it means append.

The unique position constraint is immediate in SQLite, so reorder persistence uses two phases inside the same transaction. First, all cards in affected columns receive temporary positions above the current maximum. Then the final column IDs and zero-based positions are written from the validated in-memory result. Only the moved card gets a new `updated_at`; cards shifted solely to preserve order retain theirs. Any ownership, ID, field, or target validation failure rolls back the transaction.

For a multi-operation AI result, the backend first validates every operation and simulates the complete ordered result in memory. It then starts one transaction, rechecks ownership and referenced records, stages affected positions, writes all operations, compacts all affected columns, and stores the paired user/assistant chat messages with the next two sequence values. One invalid operation or database error rolls back all board and chat writes. The external model call occurs outside the database transaction.

## Operation review

| Operation | Records and constraints used | Atomic result |
| --- | --- | --- |
| Read board | User to unique board to columns to cards | Five columns and cards returned in explicit position order |
| Rename column | Authenticated ownership join; title check | One title and column `updated_at` change |
| Create card | Authenticated target column; title/details checks; UUID | Card appended at the next contiguous position |
| Edit card | Authenticated card ownership; title/details checks | Content and card `updated_at` change; order is unchanged |
| Delete card | Authenticated card ownership; staged reindex | Card removed and source positions compacted |
| Same-column reorder | Authenticated card and target; staged reindex | The same IDs are committed at positions `0..n-1` |
| Cross-column move | Both columns must belong to the same authenticated board | Source and target become contiguous; card ID remains stable |
| Multi-card AI update | Every ID and operation validated before writing | All board operations and both messages commit or none do |

These paths cover all manual operations planned for Part 6 and all AI mutations planned for Part 9. Delete is intentionally available only to the manual API; the AI operation schema will not include it.

## Approval boundary

Approval of this document and `database-schema.json` authorizes Part 6 to implement this schema and lifecycle. Until then, no database code or developer database changes are made.
