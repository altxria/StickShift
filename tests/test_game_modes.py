from dataclasses import replace
import unittest

from characters import ROSTER
from controls.cpu import CPU
from controls.state import InputState
from core.game_modes import KING_ROTATION, KING_TARGET, MIRROR_ROUNDS, ORB_INTERVAL, ORB_TARGET
from core.match import MatchResult, MatchRules
from core.simulation import Simulation
from multiplayer.protocol import SERVER_LIMIT, decode, encode, pack_snapshot, unpack_snapshot
from stages.catalog import stage_for

IDLE = InputState()


class GameModeTests(unittest.TestCase):
    def test_sudden_shift_first_ko_and_timeout(self):
        sim = Simulation(rules=MatchRules(mode="sudden", stocks=6, item_frequency="chaos"))
        self.assertEqual([f.damage for f in sim.fighters], [125, 125])
        self.assertEqual([f.stocks for f in sim.fighters], [1, 1])
        self.assertEqual(sim.remaining_ticks, 1800)
        self.assertEqual(sim.rules.item_frequency, "off")
        sim.fighters[0].x = sim.stage.blast_left - 1
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(1, "stocks"))
        sim.restart()
        sim.remaining_ticks = 1
        sim.fighters[1].damage += 5
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(0, "time"))

    def test_king_scores_only_uncontested_grounded_presence_and_rotates(self):
        sim = Simulation(rules=MatchRules(mode="king", respawn_ticks=1))
        a, b = sim.fighters
        a.x, b.x = sim.zone.center[0] - 25, sim.zone.center[0] + 25
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.scores, [0, 0])
        b.x = sim.stage.blast_right + 20
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.scores, [1, 0])
        self.assertEqual((b.stocks, b.respawn_ticks, b.falls), (1, 1, 1))
        main_zone = sim.zone
        sim.remaining_ticks = sim.rules.duration_seconds * 60 - KING_ROTATION
        sim.step((IDLE, IDLE))
        self.assertNotEqual(sim.zone, main_zone)
        a.x, a.y = sim.zone.center[0], sim.zone.y + sim.zone.height
        sim.scores[0] = KING_TARGET - 1
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(0, "objective"))
        packed = decode(encode("state", state=pack_snapshot(sim.snapshot())), SERVER_LIMIT)["state"]
        self.assertEqual(unpack_snapshot(packed), sim.snapshot())

    def test_orb_rush_counts_one_per_landed_cast_and_respawns_orbs(self):
        lineup = (ROSTER["ice"], ROSTER["water"], ROSTER["air"])
        sim = Simulation(stage_for("battlefield", 3), MatchRules(mode="orb"), lineup)
        inputs = (IDLE,) * 3
        sim.step(inputs)
        orb, = sim.items.pickups
        for _ in range(4):
            sim.items.break_pickup(orb, 0)
        self.assertTrue(sim.items.inventory[0].awakening)
        self.assertEqual(sim.scores, [0, 0, 0])

        def cast_from(x):
            sim.items.tick = sim.tick
            a, b, c = sim.fighters
            a.respawn((x, sim.stage.main.y), 1, 0)
            b.respawn((620, sim.stage.main.y), -1, 0)
            c.respawn((680, sim.stage.main.y), -1, 0)
            sim.items.awaken(0, a, sim.stage, sim.fighters, [0, 1, 2])
            for _ in range(60):
                sim.step(inputs)

        cast_from(310)
        self.assertEqual(sim.scores[0], 0)
        cast_from(650)
        self.assertEqual(sim.items.awakening_hits[0], 2)
        self.assertEqual(sim.scores[0], 1)
        cast_from(650)
        self.assertEqual(sim.scores[0], ORB_TARGET)
        self.assertEqual(sim.result, MatchResult(0, "objective"))
        sim.restart()
        sim.step(inputs)
        for _ in range(4):
            sim.items.break_pickup(sim.items.pickups[0], 0)
        sim.next_orb = sim.tick + ORB_INTERVAL
        for _ in range(ORB_INTERVAL + 1):
            sim.step(inputs)
        self.assertEqual([p.kind for p in sim.items.pickups], ["shift"])

    def test_mirror_roulette_rerolls_between_rounds_and_finishes_the_set(self):
        sim = Simulation(rules=MatchRules(mode="mirror", countdown_ticks=2, item_seed=4))
        for round_number in range(1, 4):
            self.assertEqual(sim.round_number, round_number)
            self.assertEqual(sim.fighters[0].character, sim.fighters[1].character)
            before = sim.fighters[0].character.id
            for _ in range(2):
                sim.step((IDLE, IDLE))
            sim.fighters[1].x = sim.stage.blast_right + 20
            sim.step((IDLE, IDLE))
            self.assertEqual(sim.scores, [round_number, 0])
            if round_number < 3:
                self.assertIsNone(sim.result)
                self.assertNotEqual(sim.fighters[0].character.id, before)
                self.assertEqual(sim.snapshot().round_winner, 0)
                self.assertEqual(sim.fighters[1].falls, round_number)
        self.assertEqual(sim.result, MatchResult(0, "set"))
        sim.restart()
        for _ in range(MIRROR_ROUNDS):
            sim.countdown_ticks = 0
            sim.remaining_ticks = 1
            sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(None, "set"))

    def test_boss_bout_locks_volcanic_earth_and_timeout_loses(self):
        sim = Simulation(rules=MatchRules(mode="boss"))
        self.assertEqual(sim.stage.id, "volcanic")
        self.assertTrue(sim.rules.hazards)
        self.assertEqual(sim.remaining_ticks, 3600)
        self.assertEqual(sim.fighters[1].character.id, "earth")
        self.assertGreater(sim.fighters[1].stats.weight, ROSTER["earth"].stats.weight)
        sim.fighters[1].x = sim.stage.blast_right + 30
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(0, "stocks"))
        sim.restart()
        sim.fighters[1].damage = 120
        sim.remaining_ticks = 1
        sim.step((IDLE, IDLE))
        self.assertEqual(sim.result, MatchResult(1, "time"))

    def test_objective_cpu_can_reach_zone_and_break_orb(self):
        for mode in ("king", "orb"):
            with self.subTest(mode=mode):
                sim = Simulation(rules=MatchRules(mode=mode, item_seed=1), lineup=(ROSTER["fire"], ROSTER["fire"]))
                cpu = CPU(1)
                for _ in range(400):
                    sim.step((IDLE, cpu.controls(sim)))
                    if sim.scores[1] or sim.items.inventory[1].awakening:
                        break
                self.assertTrue(sim.scores[1] or sim.items.inventory[1].awakening)
