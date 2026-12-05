# Amendment 4 reads (two-family, per the director's cap)

- Round 1, on `bf89954d`: codex-school2 (gpt-6.2-sol, codex 0.172.0) and Grok 1.0.100; reports are .txt; both with read-only inputs
  copied to a scratch directory (no data files). Both: do not bind. Rev 2 (`00aa0131`) answers them.
- Round 2, delta on rev 2: both families. Both confirm the round-1 closures; codex finds a blocker (integers
  above 2**53). Rev 3 (`4e45b9f9`) answers them.
- Round 3, delta on rev 3: codex-school2 only (the director: Grok had no blocker). One blocker (an extra
  empty object passing the leaf pin). Rev 3.1 (`1689b2e0`) closes it; the director bound on rev 3.1 with the director's
  own diff review and no further round.
The `*-header.txt` files are the first lines of each codex run's stderr (version, model).
