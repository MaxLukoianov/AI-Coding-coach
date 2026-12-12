# CIS 117 Final Project - AI Coding Practice Coach
# Maksim Lukoianov
# Starts the Tkinter application.
"""Start the AI Coding Practice Coach."""

from gui import CoachApp


def main() -> None:
    """Open the Tkinter window and run the application."""
    app = CoachApp()
    app.mainloop()


if __name__ == "__main__":
    main()
