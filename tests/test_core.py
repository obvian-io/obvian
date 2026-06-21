"""Tests for core Petri net primitives."""

import pytest
from obvian.core import Place, Transition, PetriNet


class TestPlace:
    def test_add_tokens(self):
        p = Place("p1")
        p.add_tokens(3)
        assert p.tokens == 3

    def test_remove_tokens(self):
        p = Place("p1", tokens=5)
        p.remove_tokens(2)
        assert p.tokens == 3

    def test_remove_too_many_raises(self):
        p = Place("p1", tokens=1)
        with pytest.raises(ValueError):
            p.remove_tokens(2)


class TestTransition:
    def test_enabled_when_tokens_present(self):
        p = Place("in", tokens=1)
        t = Transition("t1", input_places=[p], output_places=[])
        assert t.is_enabled()

    def test_not_enabled_when_no_tokens(self):
        p = Place("in", tokens=0)
        t = Transition("t1", input_places=[p], output_places=[])
        assert not t.is_enabled()

    def test_fire_moves_tokens(self):
        p_in = Place("in", tokens=1)
        p_out = Place("out", tokens=0)
        t = Transition("t1", input_places=[p_in], output_places=[p_out])
        t.fire()
        assert p_in.tokens == 0
        assert p_out.tokens == 1

    def test_fire_runs_action(self):
        p = Place("in", tokens=1)
        results = []
        t = Transition("t1", input_places=[p], action=lambda: results.append("fired"))
        t.fire()
        assert results == ["fired"]

    def test_guard_blocks_firing(self):
        p = Place("in", tokens=1)
        t = Transition("t1", input_places=[p], guard=lambda: False)
        assert not t.is_enabled()
        with pytest.raises(RuntimeError):
            t.fire()

    def test_weighted_arcs(self):
        p = Place("in", tokens=3)
        t = Transition(
            "t1",
            input_places=[p],
            output_places=[],
            input_weights={"in": 2},
        )
        assert t.is_enabled()
        t.fire()
        assert p.tokens == 1


class TestPetriNet:
    def test_build_and_marking(self):
        net = PetriNet("test")
        net.add_place("a", tokens=2)
        net.add_place("b")
        assert net.marking() == {"a": 2, "b": 0}

    def test_add_transition_and_fire(self):
        net = PetriNet("test")
        net.add_place("a", tokens=1)
        net.add_place("b")
        net.add_transition("t", inputs=["a"], outputs=["b"])
        assert len(net.enabled_transitions()) == 1
        net.transitions["t"].fire()
        assert net.marking() == {"a": 0, "b": 1}

    def test_missing_place_raises(self):
        net = PetriNet("test")
        with pytest.raises(KeyError):
            net.add_transition("t", inputs=["nonexistent"], outputs=[])

    def test_sequential_pipeline(self):
        net = PetriNet("pipeline")
        net.add_place("p0", tokens=1)
        net.add_place("p1")
        net.add_place("p2")
        net.add_transition("t1", inputs=["p0"], outputs=["p1"])
        net.add_transition("t2", inputs=["p1"], outputs=["p2"])

        net.transitions["t1"].fire()
        assert net.marking() == {"p0": 0, "p1": 1, "p2": 0}
        net.transitions["t2"].fire()
        assert net.marking() == {"p0": 0, "p1": 0, "p2": 1}
