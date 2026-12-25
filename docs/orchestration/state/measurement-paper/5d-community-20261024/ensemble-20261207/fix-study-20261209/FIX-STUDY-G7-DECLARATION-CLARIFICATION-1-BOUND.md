# Bound: clarification 1 to the G7 declaration of the fix study

**The director bound `FIX-STUDY-G7-DECLARATION-CLARIFICATION-1.md` on 24 December 2026,** at sha256 `20a581d0d31d6570fb265eae16e4853e33aa5315611b2db4c88468d4179d83e9`. The file is kept byte for byte, so its first lines still call it a draft.

- **Read by:** the `review` lane, 24 December: yes at this sum.
- **Condition of the binding:** the `estimators` lane had to confirm that C1's checks can run in all 18 members. It did so on 24 December, from reading the code and from a test on made-up data. The wrappers and the real inputs were not part of that test, and member 11's ratio file at 139.57 MeV didn't exist yet.
- **State at the binding:** the director states that no grade of C1 had been computed.
- **The director's condition for the first G7 job:** each of the 18 members runs once on made-up data, with its full command and its wrapper, LL5D's from the fixed checkout, and `review` reads the output. Member 11 follows once its ratio file exists.
- **Named in the text, not on main at the binding:** the `estimators` lane's list `MEMBERS.md`. The table in section 2 holds what was taken from it.
- **It permits no run.** Each NERSC job needs its own GO.
