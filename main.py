"""Entry point for the Risk game: opens the window and main menu."""

import arcade
import arcade.gui
from game_view import RiskGame

WINDOW_TITLE = "Risk"
WINDOW_WIDTH = 1280
WINDOW_HEIGHT = 720

BACKGROUND_COLOR = arcade.color.ALMOND
TERRITORY_COUNT = 42



class HelpView(arcade.View):
    """Simple instructions screen shown from the main menu."""

    def __init__(self):
        super().__init__()
        self.manager = arcade.gui.UIManager()

    def on_show_view(self):
        """Enable the back button when this view becomes active."""
        self.manager.enable()
        arcade.set_background_color(arcade.color.DARK_BLUE_GRAY)
        anchor_layout = arcade.gui.UIAnchorLayout()
        back_button = arcade.gui.UIFlatButton(text="Back", width=160)

        @back_button.event("on_click")
        def on_click_back(_event):
            self.window.show_view(MainMenuView())

        anchor_layout.add(back_button, anchor_x="center", anchor_y="bottom", align_y=40)
        self.manager.add(anchor_layout)

    def on_hide_view(self):
        """Disable the UI manager when leaving this view."""
        self.manager.disable()

    def on_key_press(self, symbol, modifiers):
        """Return to the main menu when Escape is pressed."""
        if symbol == arcade.key.ESCAPE:
            self.window.show_view(MainMenuView())

    def on_draw(self):
        """Draw the help text and Back button."""
        self.clear()
        instructions = [
            "How to Play",
            "Goal: Control all territories to win.",
            "1. Reinforce: Click one of your territories to place available armies.",
            "2. Attack: Click your territory with at least 2 armies, then an adjacent enemy.",
            "   Click Roll to battle. Highest dice win; ties favor the defender.",
            "3. End Turn: Click End Turn when you are done attacking.",
            "4. Fortify: Move armies between adjacent territories you own, or Skip Fortify.",
            "Capture a territory during your turn to earn a card.",
        ]
        start_y = self.window.height - 100
        for index, line in enumerate(instructions):
            font_size = 32 if index == 0 else 18
            arcade.draw_text(
                line,
                self.window.width / 2,
                start_y - index * 55,
                arcade.color.WHITE,
                font_size=font_size,
                anchor_x="center",
            )
        self.manager.draw()


class MainMenuView(arcade.View):
    """The initial Main Menu screen containing the GUI buttons."""

    def __init__(self):
        super().__init__()
        # The UIManager is the backbone of the GUI system
        self.manager = arcade.gui.UIManager()

    def on_show_view(self):
        """Called when this view becomes active."""
        # Enable the UIManager to capture mouse events/clicks
        self.manager.enable()
        arcade.set_background_color(arcade.color.DARK_BLUE_GRAY)

        # Create a layout structure to hold our elements
        # UIAnchorLayout helps center our box layout on the screen
        anchor_layout = arcade.gui.UIAnchorLayout()

        # UIBoxLayout stacks widgets vertically by default
        v_box = arcade.gui.UIBoxLayout(space_between=20)

        # Add a title label
        title_label = arcade.gui.UILabel(
            text="Main Menu",
            font_size=32,
            font_name="Arial",
            text_color=arcade.color.WHITE
        )
        v_box.add(title_label)

        # Create a styled "Start Game" button
        start_button = arcade.gui.UIFlatButton(text="Start Game", width=200)
        v_box.add(start_button)

        help_button = arcade.gui.UIFlatButton(text="Help", width=200)
        v_box.add(help_button)

        quit_button = arcade.gui.UIFlatButton(text="Quit", width=200)
        v_box.add(quit_button)

        # Assign an action handler to the button's click event
        @start_button.event("on_click")
        def on_click_start(_event):
            # Instantiate the game view, set it up, and switch to it
            game_view = RiskGame()
            game_view.setup(2, lambda: self.window.show_view(MainMenuView()))
            self.window.show_view(game_view)

        @help_button.event("on_click")
        def on_click_help(_event):
            self.window.show_view(HelpView())

        @quit_button.event("on_click")
        def on_click_quit(_event):
            arcade.close_window()

        # Center the v_box within the anchor layout
        anchor_layout.add(v_box, anchor_x="center", anchor_y="center")

        # Add our layout to the UIManager
        self.manager.add(anchor_layout)

    def on_hide_view(self):
        """Called when switching away from this view."""
        # Clean up and disable the manager so it stops processing inputs
        self.manager.disable()

    def on_key_press(self, symbol, modifiers):
        if symbol == arcade.key.ESCAPE:
            arcade.close_window()

    def on_draw(self):
        """Render the menu screen."""
        self.clear()
        # Draw all GUI widgets managed by the UIManager
        self.manager.draw()

def main():
    """ Main function """
    # Create a window class. This is what actually shows up on screen
    window = arcade.Window(WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE, True)

    menu_view = MainMenuView()
    window.show_view(menu_view)

    # Start the arcade game loop
    arcade.run()

if __name__ == "__main__":
    main()
