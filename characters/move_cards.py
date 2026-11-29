"""Player-facing move names and practice tips for the roster."""

from dataclasses import dataclass


@dataclass(frozen=True)
class MoveCard:
    moves: tuple[tuple[str, str], ...]
    follow_up: str
    recovery: str


MOVE_CARDS = {
    "fire": MoveCard((("Fireball", "A fast shot that burns out over short range."),
                      ("Flame Dash", "Lunge forward behind a flame hitbox."),
                      ("Flame Rise", "Boost upward with flames around you."),
                       ("Eruption", "Ignites the ground on both sides after the initial blast.")),
                     "Follow a close Fireball with Flame Dash as the opponent lands.", "Drift inward before Flame Rise; it gains height faster than distance."),
    "water": MoveCard((("Water Orb", "A slow projectile built for longer distances."),
                       ("Tidal Whip", "Strike at midrange without moving forward."),
                        ("Geyser", "Ride a steerable jet that leaves a short wake beneath you."),
                        ("Water Barrier", "Quick guard that absorbs one shot and briefly stalls a fall.")),
                      "Walk behind a Water Orb, then use Tidal Whip at its tip.", "Hold toward the island during Geyser to steer back onstage."),
    "earth": MoveCard((("Rock Lob", "Throw a heavy, arcing projectile."),
                       ("Stone Charge", "Armored forward charge with a strong hit."),
                        ("Rising Pillar", "An armored lift that hits above and below you."),
                        ("Quake", "Grounded armored blast; delayed fault lines reach farther.")),
                      "Use Rock Lob to encourage a jump, then catch the landing with Quake.", "Save your double jump for horizontal distance; Pillar is mainly vertical."),
    "air": MoveCard((("Wind Orb", "A broad, light ranged hit."),
                     ("Gust", "Pushes fighters and redirects nearby projectiles."),
                     ("Wind Rise", "Fast, steerable lift with a generous hitbox."),
                      ("Hover Gust", "Hover and send a lingering downdraft below you.")),
                    "Push a fighter offstage with Gust, then cover their return with a forward aerial.", "Aim Wind Rise toward the stage while still outside the platform's underside."),
    "lightning": MoveCard((("Spark Bolt", "A quick projectile with short reach."),
                           ("Lightning Dash", "Burst forward through close space."),
                           ("Blink", "Teleport diagonally; solid terrain stops you."),
                            ("Thunder Mark", "Marks two staggered strikes without double-hitting a target.")),
                          "Use a quick jab, then chase the launch with a dash attack.", "Blink while you're beside the island, not directly beneath it."),
    "ice": MoveCard((("Ice Shard", "A ranged hit that briefly slows movement."),
                     ("Ice Wave", "A ground-traveling wave that stops at edges."),
                     ("Ice Lift", "Drive upward behind ice crystals."),
                      ("Ice Spikes", "A grounded spike burst leaves a frost patch ahead.")),
                    "After a shard slows a foe, send a wave along their landing platform.", "Save Ice Lift until the platform edge is within sideways drift range."),
    "metal": MoveCard((("Ricochet", "Lob shrapnel that bounces off platforms."),
                       ("Armored Ram", "A committed charge that shrugs off weak hits."),
                        ("Piston Jump", "An armored piston launch with a tall hitbox."),
                       ("Mine", "Lob a mine that arms after it lands.")),
                      "Place a mine, then use Ricochet to pressure the route around it.", "Use your double jump before Piston Jump when knocked far sideways."),
    "nature": MoveCard((("Bramble Seed", "Lob a seed that grows a slowing patch."),
                        ("Vine Pull", "Reach out and pull opponents toward you."),
                        ("Tether Rise", "Rise and pull toward a nearby ledge in range."),
                        ("Marked Snare", "Set a delayed snare at a foe's position.")),
                       "Pull a foe out of a slowing patch, then use an up attack if they rise.", "Aim Tether Rise toward the nearest ledge; the tether needs to be in range."),
    "shadow": MoveCard((("Returning Blade", "Hits on the way out and on the return trip."),
                        ("Cross-up", "Blink forward and attack behind you."),
                        ("Shadow Step", "A short directional blink with lift."),
                        ("Fade", "Pull nearby foes in and partially disappear.")),
                       "Send the blade past a foe, then Cross-up as it returns.", "Use Shadow Step beside the island; blinking can't pass through its underside."),
    "light": MoveCard((("Piercing Beam", "A fast shot that travels through opponents."),
                       ("Lens", "Mark a spot for a delayed pull."),
                       ("Radiant Rise", "A quick upward burst that can steer."),
                       ("Reflect", "Quick melee pulse with a projectile-reflect window.")),
                      "Mark a foe with Lens, then aim the beam along their escape route.", "Keep some inward drift before Radiant Rise, especially after a wide launch."),
}
