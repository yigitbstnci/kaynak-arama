# Local Archive Encryption Standard

## Algorithm
Offline archive backups use AES-256-GCM authenticated encryption with Argon2id key derivation.

## Rotation Schedule
Backup passphrases are rotated every 180 days and stored in the team offline hardware vault rather than in Git repositories.
