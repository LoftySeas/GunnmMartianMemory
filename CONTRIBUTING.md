# Contributing

Contributions are welcome for tools, tests, documentation, diagrams, and
fictional fixtures. Do not submit game images, extracted files, complete game
scripts or translations, save states, screenshots, BIOS files, or credentials.

Before opening a pull request, run:

```powershell
py -3 -m unittest discover -s tests -v
py -3 scripts/check_public_boundary.py
py -3 -m build
```

Technical claims must identify whether they are verified, inferred, or
experimental. Diagrams must retain a nearby text explanation and commands.

