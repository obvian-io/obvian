"""Core Petri net primitives: Place, Transition, PetriNet."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Place:
    """A place in the Petri net holds tokens representing state."""

    name: str
    tokens: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    def add_tokens(self, n: int = 1) -> None:
        self.tokens += n

    def remove_tokens(self, n: int = 1) -> None:
        if self.tokens < n:
            raise ValueError(
                f"Place '{self.name}' has {self.tokens} tokens, cannot remove {n}"
            )
        self.tokens -= n

    def __repr__(self) -> str:
        return f"Place({self.name!r}, tokens={self.tokens})"


@dataclass
class Transition:
    """A transition fires when all input places have sufficient tokens."""

    name: str
    input_places: list[Place] = field(default_factory=list)
    output_places: list[Place] = field(default_factory=list)
    guard: Callable[[], bool] | None = None
    action: Callable[..., Any] | None = None
    input_weights: dict[str, int] = field(default_factory=dict)
    output_weights: dict[str, int] = field(default_factory=dict)

    def is_enabled(self) -> bool:
        """Check if this transition can fire."""
        if self.guard and not self.guard():
            return False
        for place in self.input_places:
            required = self.input_weights.get(place.name, 1)
            if place.tokens < required:
                return False
        return True

    def fire(self) -> Any:
        """Fire the transition: consume input tokens, produce output tokens, run action."""
        if not self.is_enabled():
            raise RuntimeError(f"Transition '{self.name}' is not enabled")

        for place in self.input_places:
            place.remove_tokens(self.input_weights.get(place.name, 1))

        result = None
        if self.action:
            result = self.action()

        for place in self.output_places:
            place.add_tokens(self.output_weights.get(place.name, 1))

        return result

    def __repr__(self) -> str:
        return f"Transition({self.name!r})"


class PetriNet:
    """A Petri net: a collection of places and transitions defining a workflow."""

    def __init__(self, name: str = "petri_net") -> None:
        self.name = name
        self.places: dict[str, Place] = {}
        self.transitions: dict[str, Transition] = {}

    def add_place(self, name: str, tokens: int = 0, **metadata: Any) -> Place:
        place = Place(name=name, tokens=tokens, metadata=metadata)
        self.places[name] = place
        return place

    def add_transition(
        self,
        name: str,
        inputs: list[str],
        outputs: list[str],
        guard: Callable[[], bool] | None = None,
        action: Callable[..., Any] | None = None,
        input_weights: dict[str, int] | None = None,
        output_weights: dict[str, int] | None = None,
    ) -> Transition:
        input_places = [self._get_place(p) for p in inputs]
        output_places = [self._get_place(p) for p in outputs]
        transition = Transition(
            name=name,
            input_places=input_places,
            output_places=output_places,
            guard=guard,
            action=action,
            input_weights=input_weights or {},
            output_weights=output_weights or {},
        )
        self.transitions[name] = transition
        return transition

    def enabled_transitions(self) -> list[Transition]:
        return [t for t in self.transitions.values() if t.is_enabled()]

    def marking(self) -> dict[str, int]:
        """Return the current marking (token distribution) of the net."""
        return {name: place.tokens for name, place in self.places.items()}

    def _get_place(self, name: str) -> Place:
        if name not in self.places:
            raise KeyError(f"Place '{name}' not found in net '{self.name}'")
        return self.places[name]

    def __repr__(self) -> str:
        return (
            f"PetriNet({self.name!r}, "
            f"places={len(self.places)}, transitions={len(self.transitions)})"
        )
