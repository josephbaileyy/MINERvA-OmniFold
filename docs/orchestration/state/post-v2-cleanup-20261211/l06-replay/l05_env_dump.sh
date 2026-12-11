# L05 env dump: a DRAFT block for cov2d's STATUS window (not for any package login: that would change bound bytes).
# Read-only. Prints the NAMES of all exported variables and VALUES only for the allowlist below, plus tool versions.
# Nothing else's value is printed: tokens, sockets and keys stay unprinted by construction (names only).
# Every line starts "L05ENV ". Run it with the same shell the package logins use (`bash -s` over the connect's ssh),
# as early as possible, so it sees the env those logins see. Tested by test_l05_env_dump.py.
l05env() {
  local n v t
  printf 'L05ENV host=%s bash=%s\n' "$(hostname -s 2>/dev/null)" "${BASH_VERSION:-none}"
  printf 'L05ENV umask=%s\n' "$(umask)"
  for n in PYTHONPATH BASH_ENV ENV PATH LD_LIBRARY_PATH LANG; do
    if [ -n "${!n+x}" ]; then printf 'L05ENV val %s=%q\n' "$n" "${!n}"; else printf 'L05ENV unset %s\n' "$n"; fi
  done
  printf 'L05ENV names %s\n' "$(compgen -e | LC_ALL=C sort | tr '\n' ' ')"
  for t in bash awk git python3 conda; do
    v=$(command -v "$t" 2>/dev/null) || { printf 'L05ENV tool %s=absent\n' "$t"; continue; }
    case "$t" in
      awk) v="$v $( (timeout 10 awk --version 2>/dev/null || timeout 10 awk -W version 2>&1) | head -n 1)" ;;
      conda) v="$v $(timeout 20 conda --version 2>&1 | head -n 1)" ;;
      *) v="$v $(timeout 10 "$t" --version 2>&1 | head -n 1)" ;;
    esac
    printf 'L05ENV tool %s=%q\n' "$t" "$v"
  done
}
l05env
