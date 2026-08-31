# Script guide

The PowerShell and POSIX scripts start or stop the same Docker Compose `app` service from the repository root. Start scripts build and detach; stop scripts preserve the named data volume. Keep platform behavior equivalent and do not add volume deletion to stop scripts.
