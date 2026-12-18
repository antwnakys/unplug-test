"""All questions to the user go through a Prompter.

ConsolePrompter talks to a real person with print() and input().
ScriptedPrompter replays a list of answers, so tests can drive the whole
flow - and even simulate the user stopping halfway, to test resuming.
"""

from __future__ import annotations

from typing import Protocol


class Prompter(Protocol):
    def say(self, text: str = "") -> None: ...

    def ask(self, question: str) -> str: ...


class ConsolePrompter:
    def say(self, text: str = "") -> None:
        print(text)

    def ask(self, question: str) -> str:
        # input() raises EOFError on Ctrl-D and KeyboardInterrupt on Ctrl-C.
        # We let both travel up to cli.py, which says "progress saved".
        return input(question + " ").strip()


class ScriptEnded(EOFError):
    """A test's scripted answers ran out. It IS an EOFError, exactly like the
    one input() raises when the user presses Ctrl-D, so the rest of the code
    handles both the same way."""


class ScriptedPrompter:
    def __init__(self, answers: list[str]) -> None:
        self.answers = list(answers)
        self.output: list[str] = []

    def say(self, text: str = "") -> None:
        self.output.append(text)

    def ask(self, question: str) -> str:
        self.output.append(question)
        if not self.answers:
            raise ScriptEnded(question)
        return self.answers.pop(0)

    @property
    def text(self) -> str:
        return "\n".join(self.output)
