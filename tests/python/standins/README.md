# Stand-ins for Loop 006

The repository tests never make a real SSH key and never call the real GitHub tool. These three programs take their
place, first in the PATH of a test (or named by MANAGER_GH for gh):

- `ssh-keygen` writes a key-shaped pair that is not a key (random text between the usual markers) and prints a
  fingerprint for `-lf`.
- `gh` keeps « GitHub » in a JSON file (`STANDIN_GH_STATE`): the signed-in account, where it says its token is kept,
  the repositories with their deploy keys, failures to play once. `repo create` makes a bare repository under
  `STANDIN_GIT_ROOT`. `auth status` prints a made-up token on purpose, so the tests can check the engine never keeps it.
- `ssh` is the host: it serves `git-upload-pack` and `git-receive-pack` from `STANDIN_GIT_ROOT`, only to a key that is
  a deploy key of that repository in the gh state (a read-only key cannot push), and logs each call in
  `STANDIN_SSH_LOG`.
