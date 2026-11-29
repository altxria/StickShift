import unittest

from characters import METAL, ROSTER, SHADOW, WATER
from controls.state import Button, InputState
from core.match import MatchRules
from core.simulation import Simulation
from gameplay.attacks import Action
from gameplay.item_rules import ITEMS
from multiplayer.protocol import encode, decode, pack_snapshot, unpack_snapshot

IDLE = InputState()


def press(button):
    return InputState(pressed=button)


class ItemTests(unittest.TestCase):
    def setup_match(self, lineup=None, **rules):
        self.sim = Simulation(rules=MatchRules(**rules), **({"lineup": lineup} if lineup else {}))
        self.a, self.b = self.sim.fighters
        self.a.x, self.b.x = 550, 640

    def tick(self, count=1, left=IDLE, right=IDLE):
        self.sim.step((left, right))
        for _ in range(count - 1):
            self.sim.step((IDLE, IDLE))

    def collect(self, key, player=0):
        fighter = self.sim.fighters[player]
        self.sim.items.spawn(key, fighter.x, fighter.y - 28)
        self.tick(left=press(Button.GRAB) if not player else IDLE, right=press(Button.GRAB) if player else IDLE)

    def test_default_is_item_free_and_custom_rarity_can_make_shift_a_guaranteed_drop(self):
        self.setup_match()
        self.tick(280)
        self.assertFalse(self.sim.snapshot().items)
        self.setup_match(item_frequency="chaos", item_weights=(0, 0, 0, 0, 100), item_seed=7)
        self.tick(250)
        self.assertEqual([item.kind for item in self.sim.snapshot().items], ["shift"])

    def test_decoy_uses_lotus_art_in_play_but_explodes_when_collected(self):
        self.setup_match()
        self.sim.items.spawn("decoy", self.a.x, self.a.y - 28)
        self.assertEqual(self.sim.snapshot().items[0].kind, "lotus")
        self.tick(12, left=press(Button.GRAB))
        self.assertGreater(self.a.damage, 0)

    def test_shift_orb_takes_four_separate_attacks_and_awaken_consumes_it(self):
        self.setup_match()
        self.b.x = 800
        orb = self.sim.items.spawn("shift", 588, self.a.y - 40)
        for hp in (3, 2, 1, 0):
            orb.x, orb.y = 588, self.a.y - 40
            self.tick(20, left=press(Button.ATTACK))
            self.assertEqual(orb.hp, hp)
        self.assertTrue(self.sim.snapshot().fighters[0].awakening)
        self.assertFalse(self.sim.snapshot().fighters[1].awakening)
        self.b.x = 655
        self.tick(49, left=press(Button.AWAKEN))
        self.assertFalse(self.sim.snapshot().fighters[0].awakening)
        self.assertGreaterEqual(self.b.damage, 16)

    def test_weapon_changes_normal_range_but_preserves_special_and_charges(self):
        self.setup_match()
        self.collect("blade")
        self.tick(8, left=press(Button.ATTACK))
        self.assertEqual(self.b.damage, 11)
        self.assertEqual(self.sim.snapshot().fighters[0].item_charges, 5)
        self.tick(35)
        self.tick(left=press(Button.SPECIAL))
        pose = self.sim.snapshot().fighters[0]
        self.assertEqual((pose.attack_animation, pose.item_charges), ("neutral_special", 5))

    def test_lotus_wind_and_phoenix_modify_fighter_without_extra_stock(self):
        self.setup_match()
        self.a.damage = 52
        self.collect("lotus")
        self.assertEqual(self.a.damage, 22)
        self.collect("wind")
        self.assertEqual(self.a.air_jumps, 2)
        self.collect("phoenix")
        self.a.y = self.sim.stage.blast_bottom + 10
        self.tick()
        self.assertEqual((self.a.stocks, self.a.damage), (3, 22))
        self.a.y = self.sim.stage.blast_bottom + 10
        self.tick()
        self.assertEqual(self.a.stocks, 2)

    def test_vortex_bomb_consumes_one_normal_attack_and_later_bursts(self):
        self.setup_match()
        self.collect("vortex")
        self.tick(31, left=press(Button.ATTACK))
        self.assertFalse(self.sim.snapshot().fighters[0].held_item)
        self.assertTrue(any(a.kind == "vortex" for a in self.sim.snapshot().items))
        self.tick(28)
        self.assertGreater(self.b.damage, 0)

    def test_crystal_freezes_and_next_hit_can_launch(self):
        self.setup_match()
        self.collect("glacial")
        self.tick(10, left=press(Button.GRAB))
        self.assertEqual(self.b.combat.action, Action.HITSTUN)
        self.assertGreater(self.b.combat.freeze_ticks, 0)
        x, y = self.b.x, self.b.y
        self.tick(4, right=press(Button.JUMP))
        self.assertEqual((self.b.x, self.b.y), (x, y))
        self.a.x = x - 35
        self.tick(10, left=press(Button.ATTACK))
        self.assertEqual(self.b.combat.freeze_ticks, 0)
        self.assertGreater(self.b.damage, 4)

    def test_mirror_reflects_a_projectile_back_and_snapshot_round_trips(self):
        self.setup_match()
        self.collect("mirror", 1)
        self.sim.items.spawn("lotus", 740, self.b.y - 28)
        self.tick(31, left=press(Button.SPECIAL))
        self.assertLessEqual(self.b.damage, 0)
        self.assertGreater(self.a.damage, 0)
        snapshot = self.sim.snapshot()
        self.assertEqual(unpack_snapshot(decode(encode("state", state=pack_snapshot(snapshot)), 32768)["state"]), snapshot)

    def test_boomerang_hits_on_both_legs(self):
        self.setup_match()
        self.b.x = 695
        self.collect("boomerang")
        self.tick(left=press(Button.ATTACK))
        for _ in range(58):
            self.b.x, self.b.y = 695, self.sim.stage.main.y
            self.tick()
        self.assertEqual(self.b.damage, 14)

    def test_ricochet_and_shadow_cross_up_behave_differently(self):
        self.setup_match((METAL, WATER))
        self.b.x = 1080
        self.tick(56, left=press(Button.SPECIAL))
        self.assertTrue(any(p.bounced for p in self.sim.combat.projectiles))
        self.setup_match((SHADOW, WATER))
        self.b.x = 645
        self.tick(16, left=InputState(held=Button.RIGHT, pressed=Button.SPECIAL))
        self.assertGreater(self.a.x, self.b.x)
        self.assertIn("phantom", self.sim.snapshot().fighters[0].item_buffs)

    def test_all_pickups_have_a_working_activation_path(self):
        for key, item in ITEMS.items():
            with self.subTest(key=key):
                self.setup_match()
                self.collect(key)
                if item.kind in ("use", "throw"):
                    self.assertEqual(self.sim.snapshot().fighters[0].held_item, key)
                    self.tick(60, left=press(Button.GRAB))
                    self.assertNotEqual(self.sim.snapshot().fighters[0].held_item, key)
                elif item.kind == "buff" and item.ticks:
                    self.assertIn(key, self.sim.snapshot().fighters[0].item_buffs)
                elif item.kind == "weapon":
                    self.assertEqual(self.sim.snapshot().fighters[0].item_charges, item.charges)

    def test_every_fighter_can_activate_an_awakening(self):
        for character in ROSTER.values():
            with self.subTest(character=character.id):
                self.setup_match((character, WATER))
                self.sim.items.inventory[0].awakening = True
                self.tick(31, left=press(Button.AWAKEN))
                self.assertFalse(self.sim.snapshot().fighters[0].awakening)
                self.assertTrue(self.sim.snapshot().items)

    def test_each_awakening_lands_one_meaningful_hit_on_a_nearby_idle_fighter(self):
        for character in ROSTER.values():
            with self.subTest(character=character.id):
                self.setup_match((character, WATER), training=True)
                self.sim.items.inventory[0].awakening = True
                self.tick(125, left=press(Button.AWAKEN))
                self.assertGreaterEqual(self.a.damage_dealt, 32)
                self.assertLessEqual(self.a.damage_dealt, 46)

    def test_awakening_wave_can_be_avoided_instead_of_damaging_the_whole_stage(self):
        self.setup_match((ROSTER["water"], WATER), training=True)
        self.a.x, self.b.x = 700, 470  # Behind a right-facing Leviathan.
        self.sim.items.inventory[0].awakening = True
        self.tick(105, left=press(Button.AWAKEN))
        self.assertEqual(self.b.damage, 0)

    def test_four_player_awakening_respects_shield_and_never_stacks_columns(self):
        from stages.catalog import stage_for

        stage = stage_for("battlefield", 4)
        lineup = (ROSTER["lightning"], WATER, ROSTER["fire"], ROSTER["metal"])
        sim = Simulation(stage, MatchRules(training=True), lineup)
        for index, fighter in enumerate(sim.fighters):
            fighter.x = 531 + index * 105
        sim.items.inventory[0].awakening = True
        shield = InputState(held=Button.SHIELD)
        sim.step((press(Button.AWAKEN), IDLE, IDLE, shield))
        for _ in range(104):
            sim.step((IDLE, IDLE, IDLE, shield))
        self.assertEqual(sim.fighters[1].damage_received, 41)
        self.assertEqual(sim.fighters[2].damage_received, 41)
        self.assertEqual(sim.fighters[3].damage_received, 0)
