"""A GUI Object Representing A Card"""

from typing import ClassVar

import arcade
from arcade.types import Color
from arcade import Texture
from card import Card
from country import CountryEnum

# font size of territory name
LABEL_FONT_SIZE = 8
# fraction of card width army icon and territory name fill
TEXT_WIDTH_FRACTION = 0.9
# fraction of card height for army icon
ICON_HEIGHT_FRACTION = 0.6

class CardComponent:
    """Custom Class For Rendering A Card"""

    _army_textures: ClassVar[list[Texture] | None] = None
    _window_width = 0
    _window_height = 0

    def __init__(self, card: Card):
        self.card = card
        self.bounds = arcade.XYWH(0, 0, 0, 0)
        self.is_hovered = False
        self.active: bool = False
        self.selected: bool = False

    @classmethod
    def load_textures(cls) -> list[Texture]:
        """Loads army textures from memory if they are not already"""
        if cls._army_textures is None:
            cls._army_textures = \
                [arcade.load_texture("resources/a" + str(i) + ".png") for i in range(3)]
        return cls._army_textures

    def territory_name(self):
        """Returns display name of a card's territory."""
        return CountryEnum(self.card.territory).name.replace("_", " ").title()

    def set_active(self, active: bool):
        """Enable or disable selection"""
        self.active = active

    def set_selected(self, selected: bool):
        """Set card selected"""
        self.selected = selected

    def update_bounds(self, left, bottom, width, height):
        """Update the bounds of the rectangle corresponding to the card"""
        self.bounds = arcade.LBWH(left, bottom, width, height)

    def draw(self) -> None:
        """Draw the button, its outline, and its label."""
        # Choose color based on hover state
        color = Color(255,255,255) if self.selected or self.active else Color(150, 150, 150)

        if self.selected or (self.is_hovered and self.active):
            self.bounds = arcade.LBWH(self.bounds.left, self.bounds.height/4,
                                      self.bounds.width, self.bounds.height)
        else:
            self.bounds = arcade.LBWH(self.bounds.left, 0,
                                      self.bounds.width, self.bounds.height)

        # draw the actual card
        arcade.draw_rect_filled(self.bounds, color)
        arcade.draw_rect_outline(self.bounds, Color(0, 0, 0))

        # NOTE pylint can't typecheck this, so will complain unless disabled per-line, as below
        textures = self.load_textures()

        # if wildcard
        if self.card.wildcard:
            self.draw_wildcard(textures)
        else:
            self.draw_territory_card(textures)

    def draw_wildcard(self, textures):
        """Draws all 3 army icons stacked vertically."""
        bounds = self.bounds
        slot_height = bounds.height / 3
        icon_size = min(bounds.width * TEXT_WIDTH_FRACTION, slot_height)

        # infantry at top, then cavalry, then artillery at bottom
        for slot, army in enumerate((0, 1, 2)):
            center_y = bounds.top - slot_height * (slot + 0.5)
            rect = arcade.XYWH(bounds.x, center_y, icon_size, icon_size)
            arcade.draw_texture_rect(textures[army], rect) # pylint: disable=unsubscriptable-object

    def draw_territory_card(self, textures):
        """Draws army icon at top of the card with territory name under it."""
        bounds = self.bounds
        # name sits below, icon above
        split_y = bounds.bottom + bounds.height * (1 - ICON_HEIGHT_FRACTION)

        icon_size = min(bounds.width * TEXT_WIDTH_FRACTION, bounds.height * ICON_HEIGHT_FRACTION)
        icon_y = split_y + bounds.height * ICON_HEIGHT_FRACTION / 2
        rect = arcade.XYWH(bounds.x, icon_y, icon_size, icon_size)
        arcade.draw_texture_rect(textures[self.card.army], rect) # pylint: disable=unsubscriptable-object

        # wrap box leaves a margin
        label = arcade.Text(self.territory_name(), bounds.x, split_y, Color(0, 0, 0),
                            font_size=LABEL_FONT_SIZE,
                            width=int(bounds.width * TEXT_WIDTH_FRACTION),
                            multiline=True, align="center",
                            anchor_x="center", anchor_y="top")
        label.draw()


    def check_hover(self, mouse_x: int, mouse_y: int):
        """Check if the mouse cursor is inside the card."""
        # card lifts when hovered so: have to test against the whole range
        hit_area = arcade.LBWH(self.bounds.left, 0, self.bounds.width, self.bounds.height * 1.25)
        self.is_hovered = hit_area.point_in_rect((mouse_x, mouse_y))
