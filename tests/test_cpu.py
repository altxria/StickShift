import unittest

from characters import ROSTER
from characters.move_cards import MOVE_CARDS
from controls.cpu import CPU, DIFFICULTIES
from controls.state import Button, InputState
from core.arcade import BOUTS, ArcadeRun
from core.match import MatchResult, MatchRules
from core.simulation import Simulation
from core.training import TrainingOptions
from gameplay.attacks import Action
from gameplay.item_rules import ITEM_SETS
from stages.catalog import STAGES, stage_for

IDLE = InputState()
JAB = InputState(held=Button.ATTACK, pressed=Button.ATTACK)


class CPUTests(unittest.TestCase):
    def test_recovers_with_ordinary_inputs_on_both_sides_of_each_stage(self):
        for stage_id in STAGES:
            stage = stage_for(stage_id, 2)
            for character in ROSTER.values():
                for side in (-1, 1):
                    with self.subTest(stage=stage_id, fighter=character.id, side=side):
                        sim = Simulation(stage, MatchRules(training=True), (ROSTER["water"], character))
                        bot = CPU(1, dummy="Recover")
                        fighter = sim.fighters[1]
                        edge = stage.main.x if side < 0 else stage.main.right
                        fighter.x, fighter.y = edge + side * 58, stage.main.y + 45
                        fighter.grounded = False
                        fighter.horizontal_speed, fighter.vertical_speed = side, 3
                        jumped = False
                        for tick in range(135):
                            controls = bot.controls(sim)
                            jumped |= controls.just_pressed(Button.JUMP)
                            sim.step((IDLE, controls))
                            if fighter.grounded and stage.main.x <= fighter.x <= stage.main.right:
                                break
                        self.assertTrue(jumped)
                        self.assertEqual(fighter.reset_count, 0)
                        self.assertTrue(fighter.grounded)
                        self.assertLessEqual(stage.main.x, fighter.x)
                        self.assertLessEqual(fighter.x, stage.main.right)

    def test_cpu_can_finish_each_arcade_bout_against_an_idle_player(self):
        for difficulty in DIFFICULTIES:
            for i, _ in enumerate(BOUTS):
                with self.subTest(difficulty=difficulty, bout=i):
                    run = ArcadeRun("ice", difficulty, i)
                    sim = Simulation(stage_for(run.rules.stage_id, 2), run.rules, run.lineup)
                    bot = CPU(1, difficulty, seed=18)
                    for _ in range(3600):
                        sim.step((IDLE, bot.controls(sim)))
                        if sim.result:
                            break
                    self.assertEqual(sim.result, MatchResult(1, "stocks"))
                    self.assertGreater(sim.snapshot().fighters[1].damage_dealt, 0)

    def test_expert_cpu_shields_a_visible_windup_without_invulnerability(self):
        sim = Simulation()
        sim.fighters[0].x, sim.fighters[1].x = 601, 645
        sim.step((JAB, IDLE))
        bot = CPU(1, "Expert", seed=2)
        for _ in range(9):
            sim.step((IDLE, bot.controls(sim)))
        self.assertEqual(sim.fighters[1].combat.action, Action.SHIELD)
        self.assertEqual(sim.fighters[1].damage, 0)
        self.assertLess(sim.fighters[1].combat.guard, 100)

    def test_water_cpu_uses_whip_at_its_tip_instead_of_running_into_melee(self):
        sim = Simulation(lineup=(ROSTER["fire"], ROSTER["water"]))
        sim.fighters[0].x, sim.fighters[1].x = 550, 649
        cpu = CPU(1, "Expert", seed=5)
        for _ in range(18):
            sim.step((IDLE, cpu.controls(sim)))
        self.assertEqual(sim.fighters[0].damage, 10)
        self.assertAlmostEqual(sim.fighters[1].x, 649)

    def test_earth_cpu_uses_quake_to_catch_a_descending_opponent(self):
        sim = Simulation(lineup=(ROSTER["air"], ROSTER["earth"]))
        first, second = sim.fighters
        first.x, second.x = 580, 637
        first.grounded, first.y, first.vertical_speed = False, sim.stage.main.y - 38, 5
        cpu = CPU(1, "Expert", seed=5)
        for _ in range(18):
            sim.step((IDLE, cpu.controls(sim)))
        self.assertEqual(first.damage, 14)

    def test_training_reactions_wait_for_damage_and_stun_to_finish(self):
        for mode in ("Shield after hit", "Jump after hit"):
            with self.subTest(mode=mode):
                sim = Simulation(rules=MatchRules(training=True))
                sim.fighters[0].x, sim.fighters[1].x = 600, 635
                dummy = CPU(1, dummy=mode)
                self.assertEqual(dummy.controls(sim), IDLE)
                sim.step((JAB, IDLE))
                actions = []
                for _ in range(110):
                    frame = dummy.controls(sim)
                    sim.step((IDLE, frame))
                    if frame.just_pressed(Button.JUMP | Button.SHIELD):
                        actions.append(frame.pressed)
                self.assertEqual(actions, [Button.SHIELD if mode.startswith("Shield") else Button.JUMP])

    def test_arcade_retries_same_bout_then_advances_and_restarts_after_clear(self):
        run = ArcadeRun("water", "Standard")
        self.assertNotEqual(run.lineup[0], run.lineup[1])
        run.proceed(MatchResult(1, "stocks"))
        self.assertEqual(run.round_index, 0)
        win = MatchResult(0, "stocks")
        for round_index in range(len(BOUTS)):
            self.assertEqual(run.round_index, round_index)
            self.assertEqual(run.cleared(win), round_index == len(BOUTS) - 1)
            run.proceed(win)
        self.assertEqual(run.round_index, 0)

    def test_lab_spawns_real_pickups_and_awakening_without_advancing_time(self):
        sim = Simulation(rules=MatchRules(training=True))
        self.assertTrue(TrainingOptions().spawn(sim, "blade"))
        TrainingOptions.charge(sim)
        state = sim.snapshot()
        self.assertEqual(state.tick, 0)
        self.assertTrue(state.fighters[0].awakening)
        self.assertEqual(state.items[0].kind, "blade")
        sim.step((InputState(pressed=Button.GRAB), IDLE))
        self.assertEqual(sim.snapshot().fighters[0].held_item, "blade")

    def test_party_sets_filter_all_spawns_even_when_weights_target_unavailable_rarity(self):
        for key in ITEM_SETS.keys() - {"all"}:
            with self.subTest(set=key):
                sim = Simulation(rules=MatchRules(item_frequency="chaos", item_weights=(100, 0, 0, 0, 0),
                                                 item_set=key, item_seed=71))
                seen = set()
                for _ in range(2400):
                    sim.step((IDLE, IDLE))
                    seen.update(p.kind for p in sim.items.pickups)
                self.assertTrue(seen)
                self.assertLessEqual(seen, set(ITEM_SETS[key][1]))

    def test_every_playable_fighter_has_four_documented_specials(self):
        self.assertEqual(set(MOVE_CARDS), set(ROSTER))
        for card in MOVE_CARDS.values():
            self.assertEqual(len(card.moves), 4)
            self.assertTrue(card.follow_up and card.recovery)
