# pylint: disable=C0114, C0116
import json
from dataclasses import dataclass, field
from enum import Enum
from random import randint, shuffle

from artificial_player import ArtificialPlayer
from country import Country, CountryEnum
from player import Player
from card import Card
from scheduling import schedule


class Stage(Enum):
    """Phases the game moves through."""
    TERRITORY_SELECTION = 0                 #initial territory selection
    TERRITORY_REINFORCEMENT = 1
    PLACE_ARMIES = 2
    TURN_IN_CARDS = 3
    ATTACK = 4
    DAMAGE_STEP = 9
    OCCUPY = 10
    CHECK_DEFEAT = 11
    DRAW_CARD = 12
    FORTIFY = 13
    TWOP_SELECTION = 14
    NEUTRAL_SELECTION = 15
    PLAYERS_JOINING = 16
    GAME_OVER = 17

# important invariants:
# turn.selected > battle.attacked > battle.attacker_rolls > battle.defender_rolls,
# a larger one being None means all smaller must be None

INFANTRY_COUNT = [0,0,40,35,30,25,20]

# bonus armies for owning the territory of a traded in card
CARD_TERRITORY_BONUS = 2


def trade_bonus(sets_traded: int):
    """Calculates armies for nth set trade in (4, 6, 8, 10, 12, 15, then +5 each)."""
    if sets_traded <= 5:
        return 2 + 2 * sets_traded
    return 15 + 5 * (sets_traded - 6)


@dataclass
class TurnState:
    """Whose turn it is, which stage they are in, and what they have selected."""
    player: Player | None = None
    stage: Stage = Stage.PLAYERS_JOINING
    selected: Country | None = None
    conquered: bool = False         # conquered at least one territory this turn
    gained_armies: bool = False
    selected_cards: list[int] = field(default_factory=list)
    cards_submitted: int = 0


@dataclass
class Battle:
    """The territory being attacked and the dice rolled in the current attack."""
    attacked: Country | None = None
    attacker_rolls: list[int] | None = None
    defender_rolls: list[int] | None = None
    # copies of the most recent roll so the UI can still show them after the attack
    last_attacker_rolls: list[int] = field(default_factory=list)
    last_defender_rolls: list[int] = field(default_factory=list)


class GameState:  # pylint: disable=too-many-instance-attributes,too-many-public-methods
    """Holds all game data and rules for changing it."""

    def __init__(self, territories: list[Country], two_player: bool = False):
        self.territories: list[Country] = territories
        self.two_player = two_player
        self.cards = Card.new_deck(keep_wilds= not two_player)
        shuffle(self.cards)
        self.discard: list[Card] = []
        self.players: list[Player] = []
        self.armies_remaining: dict[Player, int] = {}
        self.turn = TurnState()
        self.battle = Battle()
        # tracks territory ids that earn bonus from card trade in
        self.bonus_groups: list[list[int]] = []
        # set while waiting to pick how many troops move
        self.occupy_min = 0
        self.occupy_defender = None
        self.ai_speedup: float = 1


    @classmethod
    def from_file(cls, edge_file: str, two_player: bool = False) -> "GameState":
        with open(edge_file, "r", encoding="utf-8") as file:
            edges = json.load(file)

        territories: list[Country] = []
        for i in range(len(edges)):
            territories.append(Country(country_type=CountryEnum(i)))
        for (i,adj) in enumerate(edges):
            territories[i].adj = adj

        return cls(territories, two_player)

    @property
    def winner(self) -> Player | None:
        """The last player standing, once the game is over."""
        if self.turn.stage == Stage.GAME_OVER and len(self.players) == 1:
            return self.players[0]
        return None

    def add_player(self, player: Player) -> bool:
        if (self.turn.stage != Stage.PLAYERS_JOINING
                or (self.two_player and len(self.players) >= 2)
                or len(self.players) >= 6):
            return False
        self.players.append(player)
        return True

    def start_play(self, quick: bool = False) -> bool:
        if (self.turn.stage != Stage.PLAYERS_JOINING
                or len(self.players) < 2
                or (not self.two_player and len(self.players) < 3)):
            return False

        if quick:
            shuffle(self.players)
            self.turn.player = self.players[0]
            self._deal_territories()
            self.turn.stage = Stage.ATTACK
            for player in self.players:
                self.armies_remaining[player] = 0
        else:
            for player in self.players:
                self.armies_remaining[player] = INFANTRY_COUNT[len(self.players)]
            shuffle(self.players)
            self.turn.player = self.players[0]
            self.turn.stage = Stage.TERRITORY_SELECTION

        self._ai_take_turn()
        return True

    def _deal_territories(self):
        """Randomly split territories between players, 1-5 armies each."""
        indices = list(range(len(self.territories)))
        shuffle(indices)
        for (n, i) in enumerate(indices):
            self.territories[i].owner = self.players[n % len(self.players)]
            self.territories[i].armies = randint(1, 5)

    def reachable_tiles(self, player: Player, bypass: bool = False) -> list[Country]:  # pylint: disable=too-many-return-statements
        if player != self.turn.player and not bypass:
            return []

        stage = self.turn.stage
        if stage == Stage.ATTACK:
            return self._attack_tiles(player)

        if stage == Stage.TERRITORY_SELECTION:
            # all tiles with no owner
            return [x for x in self.territories if x.owner is None]

        if stage == Stage.FORTIFY:
            return self._fortify_tiles(player)

        if stage == Stage.PLACE_ARMIES and self.bonus_groups:
            return [self.territories[i] for idxs in self.bonus_groups for i in idxs]

        if stage in (Stage.TERRITORY_REINFORCEMENT, Stage.PLACE_ARMIES):
            # all tiles owned by the current player
            return [x for x in self.territories if x.owner == player]

        return []

    def _attack_tiles(self, player: Player) -> list[Country]:
        selected = self.turn.selected
        if selected is None:
            # owned territories that have enough armies to attack
            return [x for x in self.territories if x.owner == player and x.armies > 1]
        if self.battle.attacked is None:
            # adjacent enemies, plus the selected territory itself (to deselect)
            return [x for x in self.territories
                    if x == selected
                    or (x.owner != player and x.type.value in selected.adj)]
        # target chosen: click either one to back out
        return [selected, self.battle.attacked]

    def _fortify_tiles(self, player: Player) -> list[Country]:
        selected = self.turn.selected
        if selected is not None:
            return [x for x in self.territories
                        if x == selected
                        or (x.owner == player and x.type.value in selected.adj)]
        return [x for x in self.territories
                        if x.owner == player and x.armies > 1]

    def active_dice(self, player: Player) -> int:
        attacked = self.battle.attacked
        if self.turn.stage != Stage.ATTACK or attacked is None:
            return 0
        if player == self.turn.player and self.turn.selected is not None:
            return min(3, self.turn.selected.armies-1)
        if player == attacked.owner:
            return min(2, attacked.armies)
        return 0

    def rolls(self, player: Player) -> list[int]:
        if player == self.turn.player and self.battle.attacker_rolls is not None:
            return self.battle.attacker_rolls
        if self.battle.attacked is None:
            return []
        if player == self.battle.attacked.owner and self.battle.defender_rolls is not None:
            return self.battle.defender_rolls
        return []

    def select_dice(self, player:Player, count:int) -> bool:
        if count > self.active_dice(player) or self.turn.stage != Stage.ATTACK:
            return False

        battle = self.battle
        if (player == self.turn.player and battle.attacked is not None
                and battle.attacker_rolls is None):
            battle.attacker_rolls = [randint(1, 6) for _ in range(count)]
            return True

        if (battle.attacked is not None and player == battle.attacked.owner
                and battle.attacker_rolls is not None):
            battle.defender_rolls = [randint(1, 6) for _ in range(count)]
            return True

        return False

    def select_territory(self, player: Player, territory_id: int):  # pylint: disable=too-many-branches
        if (player != self.turn.player
                or self.territories[territory_id] not in self.reachable_tiles(player)):
            return False
        clicked = self.territories[territory_id]

        if self.turn.stage == Stage.ATTACK:
            if clicked == self.battle.attacked:
                # pick a different target
                self.battle.attacked = None
            elif clicked == self.turn.selected:
                # deselect attacker (and target)
                self.turn.selected = None
                self.battle.attacked = None
            elif self.turn.selected is None:
                # first click: attacker
                self.turn.selected = clicked
            else:
                # second click: target
                self.battle.attacked = clicked
            return True

        if self.turn.stage == Stage.FORTIFY:
            if clicked == self.turn.selected:
                self.turn.selected = None
            elif self.turn.selected is None:
                self.turn.selected = clicked
            else: # currently moves every army but one
                clicked.armies += self.turn.selected.armies - 1
                self.turn.selected.armies = 1
                self.end_turn()
            return True

        if self.turn.stage in (Stage.TERRITORY_SELECTION, Stage.TERRITORY_REINFORCEMENT):
            self.armies_remaining[player] -= 1
            clicked.armies += 1
            clicked.owner = player #nop for reinforcement
            # no reachable tiles
            if all(not self.reachable_tiles(p, True) for p in self.players) and \
                self.turn.stage == Stage.TERRITORY_SELECTION:
                self.turn.stage = Stage.TERRITORY_REINFORCEMENT
            elif all(self.armies_remaining[p] <= 0 for p in self.players):
                self.turn.stage = Stage.PLACE_ARMIES # is overwritten by start_turn, doesn't matter
            self.end_turn()
            return True

        if self.turn.stage == Stage.PLACE_ARMIES:
            if self.bonus_groups:
                # both bonus armies go on chosen territory
                clicked.armies += CARD_TERRITORY_BONUS
                self.armies_remaining[player] -= CARD_TERRITORY_BONUS
                self.bonus_groups = []
            else:
                clicked.armies += 1
                self.armies_remaining[player] -= 1
            if self.armies_remaining[player] == 0:
                self.turn.stage = Stage.ATTACK
            return True

        self.turn.selected = self.territories[territory_id]
        return True

    def selectable_cards(self, player: Player) -> list[int]:
        """Indices of cards that can be added to current selection
        to build valid set."""
        if player != self.turn.player or self.turn.stage != Stage.TURN_IN_CARDS:
            return []

        chosen = set(self.turn.selected_cards)
        if len(chosen) >= 3:
            return []

        selectable: set[int] = set()
        for combo in player.hand.valid_sets():
            if chosen <= set(combo):
                for i in combo:
                    if i not in chosen:
                        selectable.add(i)
        return sorted(selectable)

    def select_card(self, player: Player, card: int):
        if player != self.turn.player or self.turn.stage != Stage.TURN_IN_CARDS:
            return

        # deselecting a card
        if card in self.turn.selected_cards:
            self.turn.selected_cards.remove(card)
            return

        #check legality
        if card not in self.selectable_cards(player):
            return

        self.turn.selected_cards.append(card)

        # if 3 have been selected, trade them in
        if len(self.turn.selected_cards) == 3:
            # check before removing cards from hand
            bonus_options = self._card_territory_options(player, self.turn.selected_cards)

            # put removed cards in discard
            for idx in self.turn.selected_cards:
                self.discard.append(player.hand.cards[idx])

            for idx in sorted(self.turn.selected_cards, reverse = True):
                del player.hand.cards[idx]

            self.turn.selected_cards = []
            # trade bonus increases across whole game
            self.turn.cards_submitted += 1
            self.armies_remaining[player] += trade_bonus(self.turn.cards_submitted)
            # owning a card territory gives 2 more armies, but only one territory per set
            # additionally, only one such bonus per turn
            if bonus_options:
                if not self.bonus_groups:
                    self.armies_remaining[player] += CARD_TERRITORY_BONUS
                self.bonus_groups.append(bonus_options)

    def _card_territory_options(self, player: Player, card_indices: list[int]) -> list[int]:
        """Ids of territories the player owns that are on cards being traded in."""
        options: list[int] = []
        for i in card_indices:
            card = player.hand.cards[i]
            # check wildcard first
            if (not card.wildcard
                    and self.territories[card.territory].owner == player
                    and card.territory not in options):
                options.append(card.territory)
        return options

    def attack_roll(self, player: Player) -> bool:
        """Roll max dice for both sides. Called by the Roll button."""
        if (self.turn.stage != Stage.ATTACK or player != self.turn.player
                or self.turn.selected is None or self.battle.attacked is None):
            return False
        defender = self.battle.attacked.owner
        if defender is None:
            return False
        if not self.select_dice(player, self.active_dice(player)):
            return False
        if not self.select_dice(defender, self.active_dice(defender)):
            return False
        return self.do_damage()

    def occupy_range(self):
        """Returns the min and max armies that can move in."""
        attacker = self.turn.selected
        if self.turn.stage != Stage.OCCUPY or attacker is None:
            return None
        # at least one troop always stays behind
        return (self.occupy_min, self.occupy_min + attacker.armies - 1)

    def confirm_occupy(self, player: Player, total: int):
        """
        Finishes moving with total num armies in the new territory.
        Also checks if opponent defeated.
        """
        limits = self.occupy_range()
        if limits is None or player != self.turn.player:
            return False
        if not limits[0] <= total <= limits[1]:
            return False

        extra = total - self.occupy_min
        self.turn.selected.armies -= extra
        self.battle.attacked.armies += extra

        defender = self.occupy_defender
        self.occupy_defender = None
        self.occupy_min = 0
        self.turn.stage = Stage.ATTACK
        self._reset_attack()
        self._check_defeat(defender)
        return True

    def _reset_attack(self):
        self.battle.attacker_rolls = None
        self.battle.defender_rolls = None
        self.battle.attacked = None
        self.turn.selected = None

    def skip_attacking(self, player: Player):
        if player == self.turn.player and self.turn.stage == Stage.ATTACK:
            self.turn.stage = Stage.CHECK_DEFEAT

    def can_skip(self, player: Player) -> bool:
        if player != self.turn.player or self.turn.stage in (
                Stage.TERRITORY_REINFORCEMENT, Stage.TERRITORY_SELECTION, Stage.PLACE_ARMIES):
            return False

        return self.turn.stage == Stage.ATTACK

    def can_finish_trading(self, player: Player) -> bool:
        """Trading is optional below 5 cards."""
        return (player == self.turn.player and self.turn.stage == Stage.TURN_IN_CARDS
                and len(player.hand.cards) < 5)

    def finish_trading(self):
        """Leave the card trade in stage"""
        player = self.turn.player
        if player is not None and self.can_finish_trading(player):
            self.turn.selected_cards = []
            self.turn.stage = Stage.PLACE_ARMIES


    def can_skip_fortify(self, player: Player) -> bool:
        return player == self.turn.player and self.turn.stage == Stage.FORTIFY

    def skip_fortify(self):
        """Skip fortifying. end_turn clears selection."""
        if self.turn.stage == Stage.FORTIFY:
            self.end_turn()

    def _start_turn(self, player: Player):
        if not isinstance(self.turn.player, ArtificialPlayer):
            self.ai_speedup = 1
        if self.turn.stage in (Stage.TERRITORY_SELECTION, Stage.TERRITORY_REINFORCEMENT):
            return

        self.bonus_groups = []
        # Automatically get `max(controlled_territories // 3, 3)` armies
        owned = len(player.controlled_territories(self.territories))
        self.armies_remaining[player] += max(owned // 3, 3)

        # calculate continent bonuses
        bonuses: list[int] = [5, 2, 3, 5, 7, 2]
        for i in range(6):
            needed = CountryEnum.countries_in_continent(i)
            has_all: bool = True
            for country_id in needed:
                has_all &= self.territories[country_id].owner == player
            if has_all:
                self.armies_remaining[player] += bonuses[i]

        # if has cards to turn in, set to Stage.TURN_IN_CARDS
        if player.hand.can_use():
            self.turn.stage = Stage.TURN_IN_CARDS
        # otherwise, move straight to Stage.place_armies
        else:
            self.turn.stage = Stage.PLACE_ARMIES

    def _ai_take_turn(self):
        player = self.turn.player

        if not isinstance(player, ArtificialPlayer) or self.turn.stage == Stage.GAME_OVER:
            return

        if self.turn.stage in (Stage.TERRITORY_SELECTION, Stage.TERRITORY_REINFORCEMENT):
            schedule(self._ai_setup_place, 0.5 * self.ai_speedup, player)
            return

        if self.turn.stage == Stage.TURN_IN_CARDS:
            self._ai_trade_cards(player)
            self.turn.stage = Stage.PLACE_ARMIES
            schedule(self._ai_reinforce, 1.5 * self.ai_speedup, player)
            return

        if self.turn.stage == Stage.PLACE_ARMIES:
            schedule(self._ai_reinforce, 1.5 * self.ai_speedup, player)
        elif self.turn.stage == Stage.ATTACK:
            schedule(self._ai_attack, 1.5 * self.ai_speedup, player)

    def _ai_setup_place(self, player):
        """Places one army during territory setup and reinforcement."""
        stage = self.turn.stage

        if (player != self.turn.player
                or stage not in (Stage.TERRITORY_SELECTION, Stage.TERRITORY_REINFORCEMENT)):
            return

        options = self.reachable_tiles(player)

        if stage == Stage.TERRITORY_SELECTION:
            territory_id = player.place_unoccupied(options)
        else:
            territory_id = player.place_occupied(options)

        self.select_territory(player, territory_id)

    def _ai_trade_cards(self, player: ArtificialPlayer):
        while player.hand.can_use():
            for card in player.hand.valid_sets()[0]:
                self.select_card(player, card)

        self.bonus_groups = []

    def _ai_reinforce(self, player: ArtificialPlayer):
        if self.turn.stage != Stage.PLACE_ARMIES:
            return

        self.turn.selected = None
        placements: dict[Country, int] =\
                player.reinforce(self.armies_remaining[player], self.territories)
        wait_time = 0.0

        def set_selected_territory(country: Country):
            self.turn.selected = country
            schedule(place_reinforcments, 1 * self.ai_speedup, country)

        def place_reinforcments(country: Country):
            amount = placements.pop(country)
            country.armies += amount
            self.armies_remaining[player] -= amount

        def await_attack():
            self.turn.selected = None
            self.turn.stage = Stage.ATTACK
            schedule(self._ai_attack, 1.5 * self.ai_speedup, player)

        for (i, country) in enumerate(list(placements.keys())):
            schedule(set_selected_territory, i * 2 * self.ai_speedup, country)
            wait_time += 2

        schedule(await_attack, wait_time * self.ai_speedup)

    def _ai_attack(self, player: ArtificialPlayer):
        if self.turn.stage != Stage.ATTACK:
            return

        move: tuple[Country, Country] | None = player.attack(self.territories)

        def after_attack():
            if self.turn.stage != Stage.ATTACK:
                return

            if self.battle.attacked is not None:
                self._reset_attack()
                self.turn.selected = None
                self.turn.stage = Stage.FORTIFY
                schedule(self._ai_fortify, 1.5 * self.ai_speedup, player)
                return

            self._ai_attack(player)

        def roll_round():
            if self.turn.stage != Stage.ATTACK:
                return

            if (self.battle.attacked is not None and self.attack_roll(player)
                    and self.battle.attacked is not None):
                schedule(roll_round, 1 * self.ai_speedup)
                return

            schedule(after_attack, 1 * self.ai_speedup)

        def attack():
            if move is not None:
                roll_round()

        if move is not None:
            self.turn.selected = move[0]
            if self.select_territory(player, move[1].type.value) is False:
                self._reset_attack()
                self.turn.stage = Stage.FORTIFY
                schedule(self._ai_fortify, 1.5 * self.ai_speedup, player)
                return
            schedule(attack, 1 * self.ai_speedup)

        else:
            self.turn.stage = Stage.FORTIFY
            self.turn.selected = None
            schedule(self._ai_fortify, 1.5 * self.ai_speedup, player)

    def _ai_fortify(self, player: ArtificialPlayer):
        move: tuple[Country, Country, int] | None = player.fortify(self.territories)

        if move is not None:
            self.turn.selected = move[0]

        def fortify():
            if move is not None:
                move[0].armies -= move[2]
                move[1].armies += move[2]

            schedule(self.end_turn, 1 * self.ai_speedup)

        schedule(fortify, 1 * self.ai_speedup)

    def end_turn(self):
        if self.turn.stage in (Stage.GAME_OVER, Stage.OCCUPY):
            return
        self._reset_attack()
        assert self.turn.player is not None
        # one card per turn if the player conquered at least one territory
        if self.turn.conquered and self.cards:
            if len(self.cards) == 0:
                temp = self.cards
                self.cards = self.discard
                self.discard = temp
                shuffle(self.cards)
            self.turn.player.hand.add_card(self.cards.pop())
        self.turn.conquered = False

        if self.turn.stage == Stage.ATTACK:
            self.turn.stage = Stage.FORTIFY
            return

        next_index = (self.players.index(self.turn.player) + 1) % len(self.players)
        self.turn.player = self.players[next_index]
        self._start_turn(self.turn.player)
        self._ai_take_turn()

        # Enable once PLACE_ARMIES is playable and start_play fills armies_remaining
        # if self.turn.stage not in (Stage.TERRITORY_SELECTION, Stage.TERRITORY_REINFORCEMENT):
        #     self._start_turn(self.turn.player)


    def do_damage(self):
        battle = self.battle
        attacker = self.turn.selected
        if (battle.attacker_rolls is None or battle.defender_rolls is None
                or battle.attacked is None or attacker is None):
            return False

        # keep a sorted copy for the UI, highest first
        battle.last_attacker_rolls = sorted(battle.attacker_rolls, reverse=True)
        battle.last_defender_rolls = sorted(battle.defender_rolls, reverse=True)

        attack = list(battle.last_attacker_rolls)
        defend = list(battle.last_defender_rolls)
        while attack and defend:
            # ties go to the defender
            if attack.pop(0) > defend.pop(0):
                battle.attacked.armies -= 1
            else:
                attacker.armies -= 1

        if battle.attacked.armies <= 0:
            # moves as many armies as dice rolled
            # attacker then picks how many extra also move
            moved = len(battle.attacker_rolls)
            self.occupy_defender = battle.attacked.owner
            self.occupy_min = moved
            battle.attacked.owner = self.turn.player
            battle.attacked.armies = moved
            attacker.armies -= moved
            battle.attacker_rolls = None
            battle.defender_rolls = None
            self.turn.conquered = True
            self.turn.stage = Stage.OCCUPY
            if isinstance(self.turn.player, ArtificialPlayer):
                # AI player always moves min troops
                self.confirm_occupy(self.turn.player, moved)
        else:
            battle.attacker_rolls = None
            battle.defender_rolls = None
            if attacker.armies < 2:
                self._reset_attack()
        return True

    def _check_defeat(self, defender: Player | None):
        """Remove defender if they lost their last territory.
        Ends the game if only one player is left."""
        if defender is None or defender.controlled_territories(self.territories):
            return
        self.players.remove(defender)
        self.armies_remaining.pop(defender, None)

        # conqueror takes eliminated player cards
        conqueror = self.turn.player
        if conqueror is not None:
            for card in defender.hand.cards:
                conqueror.hand.add_card(card)
        defender.hand.cards.clear()
        defender.hand.components.clear()

        if len(self.players) == 1:
            self.turn.stage = Stage.GAME_OVER

#
# 1. Determine Play Order
# 2. Color Selection
# 3. Territory Selection (continues until no unclaimed territories)
# 4. Territory Reinforcement (continues until no remaining armies)
# 5. Move to Turns
