# Run of Loop 008: secrets given to a session, by name

2026-12-23. An engine of its own (`python3 -m manager serve`, port 8745, tmux socket `mgr-loop008`, its own data
folder `$RUN/data`, started with `env -i`). A stand-in vault: a provider program (`MANAGER_SECRETS_COMMAND`) that
reads a small state file, open or closed, and answers the values or « the vault is closed ». A stand-in `claude`
first in `PATH` prints the value of `DEMO_TOKEN` and `MANAGER_SECRETS`, then waits. The value was made for this run
only; this transcript shows it as `<THE VALUE>`. After the run, the value was searched in every file of the data
folder, in the engine's log, in tmux's environment (global and the session's) and in every process's command line.
The engine was stopped with `manager stop` and its tmux server ended.

### POST /sessions with secrets [DEMO_TOKEN] -> 201
```json
{
 "id": "e690c7b4",
 "state": "running",
 "secrets": [
  "DEMO_TOKEN"
 ]
}
```

Its screen (the stand-in prints what it got; the value replaced here): {"text": "stand-in claude: DEMO_TOKEN is [<THE VALUE>], MANAGER_SECRETS is [DEMO_TOKEN]
The value itself on that screen: True

### GET /secrets -> 200
```json
{
 "provider": true,
 "command": "provider",
 "ticket_life_s": 90.0,
 "journal": [
  {
   "at": 1798064930.0434532,
   "session": "e690c7b4",
   "names": [
    "DEMO_TOKEN"
   ],
   "what": "given",
   "note": ""
  }
 ]
}
```

### POST /sessions with the vault closed -> 409 (sessions before 1, after 1)
```json
{
 "error": "the secrets could not be given: the vault is closed: the owner opens it with his password"
}
```

### POST /sessions/<id>/restart with the vault closed -> 409
```json
{
 "error": "the secrets could not be given: the vault is closed: the owner opens it with his password"
}
```

The value in a file of the data folder: none; in tmux's environment: False; on a process's command line: none
