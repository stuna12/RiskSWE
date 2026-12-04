"""Slider for choosing how many troops to move."""

import arcade
from arcade.types import Color

SLIDER_WIDTH = 460
SLIDER_HEIGHT = 240
PADDING = 40
HANDLE_RADIUS = 11
BUTTON_WIDTH = 120
BUTTON_HEIGHT = 40


class TroopSlider:  # pylint: disable=too-many-instance-attributes
    """
    Players can drag the slider to pick the number of troops to move and
    finish by clicking OK.
    """

    def __init__(self, on_confirm):
        self.on_confirm = on_confirm
        self.visible = False
        self.low = 0
        self.high = 0
        self.value = 0
        self.title = ""
        self.dragging = False
        # clickable stuff
        self.track_left = 0
        self.track_right = 1
        self.track_y = 0
        self.ok_button = arcade.LBWH(0, 0, 0, 0)

    def open(self, title, low, high):
        """Shows the slider for low to high troops. Starts at min."""
        self.title = title
        self.low = low
        self.high = high
        self.value = low
        self.dragging = False
        self.visible = True

    def close(self):
        """Hides the slider."""
        self.visible = False
        self.dragging = False

    def set_from_x(self, x):
        """Picks the troop count using screen x position."""
        fraction = (x - self.track_left) / (self.track_right - self.track_left)
        fraction = max(0.0, min(1.0, fraction))
        self.value = round(self.low + fraction * (self.high - self.low))

    def on_mouse_press(self, x, y):
        """
        Players can grab the slider or click OK to finish.
        Slider takes every click when open.
        """
        if not self.visible:
            return False

        if self.ok_button.point_in_rect((x, y)):
            value = self.value
            self.close()
            self.on_confirm(value)
        elif (self.track_left - HANDLE_RADIUS <= x <= self.track_right + HANDLE_RADIUS
              and abs(y - self.track_y) <= HANDLE_RADIUS * 2):
            self.dragging = True
            self.set_from_x(x)
        return True

    def on_mouse_drag(self, x):
        """Move the slider with the mouse."""
        if self.visible and self.dragging:
            self.set_from_x(x)

    def on_mouse_release(self):
        """Stop dragging."""
        self.dragging = False

    def draw(self, width, height):
        """Draws the slider and OK button."""
        if not self.visible:
            return

        left = width / 2 - SLIDER_WIDTH / 2
        bottom = height / 2 - SLIDER_HEIGHT / 2
        center_x = width / 2
        self.track_left = left + PADDING
        self.track_right = left + SLIDER_WIDTH - PADDING
        self.track_y = bottom + 105
        self.ok_button = arcade.LBWH(center_x - BUTTON_WIDTH / 2, bottom + 20,
                                     BUTTON_WIDTH, BUTTON_HEIGHT)

        background = arcade.LBWH(left, bottom, SLIDER_WIDTH, SLIDER_HEIGHT)
        arcade.draw_rect_filled(arcade.LBWH(0, 0, width, height), Color(0, 0, 0, 120))
        arcade.draw_rect_filled(background, Color(30, 30, 40, 235))
        arcade.draw_rect_outline(background, arcade.color.WHITE, 2)

        arcade.Text(self.title, center_x, background.top - 28, arcade.color.WHITE, font_size=18,
                    bold=True, anchor_x="center", anchor_y="center").draw()
        arcade.Text(str(self.value), center_x, background.top - 75, arcade.color.WHITE,
                    font_size=36, bold=True, anchor_x="center", anchor_y="center").draw()

        # slider
        fraction = (self.value - self.low) / (self.high - self.low)
        handle_x = self.track_left + fraction * (self.track_right - self.track_left)
        arcade.draw_line(self.track_left, self.track_y, self.track_right, self.track_y,
                         arcade.color.GRAY, 4)
        arcade.draw_line(self.track_left, self.track_y, handle_x, self.track_y,
                         arcade.color.ORANGE, 4)
        arcade.draw_circle_filled(handle_x, self.track_y, HANDLE_RADIUS, arcade.color.WHITE)
        arcade.draw_circle_outline(handle_x, self.track_y, HANDLE_RADIUS, arcade.color.BLACK, 2)

        arcade.Text(str(self.low), self.track_left, self.track_y - 24,
                    arcade.color.LIGHT_GRAY, font_size=12,
                    anchor_x="center", anchor_y="center").draw()
        arcade.Text(str(self.high), self.track_right, self.track_y - 24,
                    arcade.color.LIGHT_GRAY, font_size=12,
                    anchor_x="center", anchor_y="center").draw()

        # OK button
        arcade.draw_rect_filled(self.ok_button, Color(40, 140, 60, 255))
        arcade.draw_rect_outline(self.ok_button, arcade.color.BLACK, 2)
        arcade.Text("OK", self.ok_button.x, self.ok_button.y, arcade.color.WHITE,
                    font_size=16, bold=True,
                    anchor_x="center", anchor_y="center").draw()
