# Bound: the rules for binned IBU on the simulated data of FEATURES-139

The director bound them on 25 December 2026, as committed at c5e2e765c2ec1ea434d1e0ed8788553e635bc2c6, after `review`'s yes. At that time no job of FEATURES-139 had started, and this program had not been run on the event file. <!-- absence-ok: this lane's own status at the binding, as the director stated it, not a claim that a result does not exist -->

| file | sha256 |
|---|---|
| `RULES.md` | b4712b9e194768f1ff1c5a1788462b6190402c5255826bbe0239b3b53165ea65 |
| `IBU-WORDS.md` | 35a4ecc66fb87f61ae48e356221e1033c87d14748b6b6fa37ea3737d0a071fc0 |
| `nd-unfolding/ibu_features139/ibu_features139.py` | cf230915a85ebb6171cdeffae7420a8f8e785537383cf56bbbccf6b82f5a0fe4 |

These three keep their bytes. Where `RULES.md` still says "not bound yet", or lists an open question for the director, this file holds.

**What is allowed:** this one program may read version 2's event file at home, for one run, from a clean clone of main. The file is opened for reading only.

**What happens to the result:** it goes into a closed folder, and its sha256 goes to the director. Nobody opens it, not even its author, until OmniFold's result is there too and the director opens both. Then `compare` runs first.

**Added after the binding:** tests for four controls that `review`'s own planted faults had shown uncovered. They change the tests and `mutants.txt` only.
