import unittest

from characters import AIR, EARTH, FIRE, ICE, LIGHTNING, ROSTER, WATER
from controls.state import Button, InputState
from core.match import MatchRules
from core.simulation import Simulation
from gameplay.attacks import Action
from stages.catalog import STAGES, stage_for

IDLE = InputState()
JAB = InputState(pressed=Button.ATTACK)
SHIELD = InputState(held=Button.SHIELD, pressed=Button.SHIELD)


def special(direction=Button.NONE):
    return InputState(held=direction, pressed=Button.SPECIAL)


def tick(sim, n=1, left=IDLE, right=IDLE):
    for _ in range(n):
        sim.step((left, right))


class ExpansionTests(unittest.TestCase):
    def test_all_roster_members_and_every_stage_start_valid_matches(self):
        self.assertEqual(len(ROSTER), 10)
        self.assertEqual(len(STAGES), 5)
        for stage_id in STAGES:
            for count in (2, 3, 4):
                stage = stage_for(stage_id, count)
                lineup = tuple(ROSTER.values())[-count:]
                sim = Simulation(stage, MatchRules(stage_id=stage_id), lineup)
                sim.step((IDLE,) * count)
                self.assertEqual(len(sim.snapshot().fighters), count)
                self.assertTrue(all(stage.main.x < x < stage.main.right and y == stage.main.y for x, y in stage.spawns))
                self.assertTrue(all(f.grounded for f in sim.fighters))

    def test_expanded_fighters_have_four_working_special_inputs(self):
        verbs = ((Button.NONE, "neutral"), (Button.RIGHT, "side"), (Button.UP, "up"), (Button.DOWN, "down"))
        for character in ROSTER.values():
            for direction, direction_name in verbs:
                with self.subTest(character=character.id, special=direction_name):
                    sim = Simulation(lineup=(character, WATER))
                    tick(sim, left=special(direction))
                    self.assertEqual(sim.snapshot().fighters[0].attack_animation, f"{direction_name}_special")
                    effect_seen = False
                    for _ in range(28):
                        tick(sim)
                        snapshot = sim.snapshot()
                        effect_seen |= bool(snapshot.hitboxes or snapshot.effects or snapshot.projectiles)
                    self.assertTrue(effect_seen)

    def test_earth_armor_takes_damage_without_light_hit_interrupting_quake(self):
        sim = Simulation(lineup=(EARTH, FIRE))
        sim.fighters[0].x, sim.fighters[1].x = 600, 630
        tick(sim, left=special(Button.DOWN))
        tick(sim, 7)
        tick(sim, right=JAB)
        tick(sim, 5)
        earth, fire = sim.snapshot().fighters
        self.assertEqual(earth.damage, 7)
        self.assertEqual(earth.attack_animation, "down_special")
        self.assertEqual(fire.damage, 14)
        self.assertIn("armor", {event.kind for event in sim.snapshot().effects})

    def test_eruption_and_quake_punish_space_outside_the_initial_hit(self):
        for character in (FIRE, EARTH):
            with self.subTest(character=character.id):
                sim = Simulation(lineup=(character, WATER))
                sim.fighters[0].x, sim.fighters[1].x = 550, 680
                tick(sim, left=special(Button.DOWN))
                tick(sim, character.attacks["down_special"].startup)
                self.assertEqual(sim.fighters[1].damage, 0)
                tick(sim, 16)
                self.assertEqual(sim.fighters[1].damage, 12)

    def test_ice_down_special_leaves_a_frost_trap_for_a_late_approach(self):
        sim = Simulation(lineup=(ICE, WATER))
        ice, water = sim.fighters
        ice.x, water.x = 550, 840
        tick(sim, left=special(Button.DOWN))
        tick(sim, 55)
        self.assertEqual(water.damage, 0)
        water.x = 658
        tick(sim)
        self.assertEqual(water.damage, 8)
        self.assertGreater(water.combat.frost_ticks, 0)

    def test_up_special_pressed_in_a_short_hitstun_is_consumed_once(self):
        sim = Simulation()
        fire = sim.fighters[0]
        fire.x, fire.y, fire.grounded, fire.vertical_speed = 165, 716, False, 12
        fire.combat.enter(Action.HITSTUN, 4)
        tick(sim, left=special(Button.UP | Button.RIGHT))
        self.assertEqual(fire.combat.action, Action.HITSTUN)
        tick(sim, 9)
        self.assertFalse(fire.combat.recovery_available)
        self.assertLess(fire.vertical_speed, 0)

    def test_air_down_special_holds_height_briefly(self):
        sim = Simulation(lineup=(AIR, FIRE))
        air = sim.fighters[0]
        air.y, air.vertical_speed, air.grounded = 292, 5, False
        tick(sim, left=special(Button.DOWN))
        tick(sim, 7)
        y = air.y
        tick(sim, 10)
        self.assertLess(air.y, y)
        self.assertGreater(air.y, y - 25)

    def test_lightning_blink_stops_at_solid_underside(self):
        sim = Simulation(lineup=(LIGHTNING, FIRE))
        lightning = sim.fighters[0]
        lightning.x, lightning.y, lightning.grounded = 640, 660, False
        tick(sim, left=special(Button.UP))
        tick(sim, 5)
        self.assertFalse(sim.snapshot().fighters[0].recovery_available)
        self.assertAlmostEqual(lightning.y, sim.stage.main.bottom + lightning.stats.body_height)

    def test_ice_frost_is_temporary_and_repeated_hits_do_not_refresh_it(self):
        sim = Simulation(lineup=(ICE, FIRE))
        ice, fire = sim.fighters
        ice.x, fire.x = 560, 635
        tick(sim, left=special())
        tick(sim, 18)
        first = sim.snapshot().fighters[1]
        self.assertEqual(first.damage, 7)
        self.assertGreater(first.frost_ticks, 0)
        tick(sim, 23)
        ice.x, fire.x, fire.y = 560, 635, float(sim.stage.main.y)
        fire.horizontal_speed = fire.vertical_speed = 0
        fire.grounded = True
        tick(sim, left=special())
        tick(sim, 20)
        second = sim.snapshot().fighters[1]
        self.assertEqual(second.damage, 14)
        self.assertEqual(second.frost_ticks, 0)

    def test_timed_shield_parries_but_held_shield_loses_guard(self):
        for timed in (False, True):
            sim = Simulation()
            sim.fighters[0].x, sim.fighters[1].x = 600, 634
            tick(sim, left=JAB, right=IDLE if timed else SHIELD)
            tick(sim, 4, right=IDLE if timed else InputState(held=Button.SHIELD))
            tick(sim, right=SHIELD if timed else InputState(held=Button.SHIELD))
            left, right = sim.snapshot().fighters
            self.assertEqual(right.damage, 0)
            self.assertEqual(right.shield == 100, timed)
            self.assertEqual(left.hitlag, 9 if timed else 3)

    def test_volcanic_vent_warns_only_when_enabled_and_hits_once_per_cycle(self):
        for hazards in (False, True):
            stage = stage_for("volcanic", 2)
            sim = Simulation(stage, MatchRules(stage_id=stage.id, hazards=hazards))
            first = sim.fighters[0]
            first.x = 639
            tick(sim, 345)
            self.assertEqual(sim.snapshot().hazard_phase, "warning" if hazards else "")
            self.assertEqual(first.damage, 0)
            tick(sim, 80)
            self.assertEqual(first.damage, 9 if hazards else 0)
            self.assertNotEqual(first.combat.action, Action.SHIELD_BREAK)
