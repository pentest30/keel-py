# AEP V6 bridge experiment
Run `pip install lark` then `python v5.py` and `python v6.py`.
The V6 compiler recognizes exact synthetic C# method shapes and extracts V5 parameters. It rejects other shapes conservatively. It is not Roslyn, does not resolve DI, and does not compile C#. The V5 simulator is reused, not an independent oracle. Matching the manually authored parameters and verdicts tests the bridge only. Whitespace invariance and unknown/unsupported cases are checked. No Keel or token benchmark was executed.
