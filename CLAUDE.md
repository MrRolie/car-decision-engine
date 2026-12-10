# Car Decision Engine

This folder holds a car-cost engine: keep the car you have, buy used, buy new, lease, or go without one, compared
on the person's own numbers in today's dollars.

**To answer someone's car question, use the skill in `.claude/skills/cde/`.** It asks for their numbers in one
message, writes a scenario file, runs `uv run cde run <file>`, and reads the answer back with every number's
source. Never do the engine's arithmetic yourself, and never bend a number toward any choice.

**If you are changing the engine itself,** read `AGENTS.md` first: it holds the working rules (design before
code, a failing test before a bug fix, the honesty contract).
