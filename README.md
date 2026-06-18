# Chess Bot

A small Python chess application with a graphical interface, legal move validation, move history, and adjustable bot difficulty based on Elo-style levels.

The game uses `python-chess` for the chess rules and `pygame` for the interface.

## Features

- Play chess against a local bot
- Elo-style difficulty levels from 400 to 2200
- Randomized bot thinking time between 0.5 and 3.5 seconds
- Legal move highlighting
- Last move highlighting
- Check, checkmate, stalemate, and draw detection
- Move history panel
- Play as White or Black
- Undo move support
- Board flip option

## Requirements

- Python 3.10 or newer
- `pygame`
- `chess`

## Installation

Clone the repository, then install the dependencies:

```bash
pip install -r requirements.txt
```

## Run

```bash
python scacchi_bot.py
```

On Windows, you can also use:

```bash
avvia_scacchi.bat
```

## Self-Test

Run the built-in self-test to check the bot logic and pygame rendering setup:

```bash
python scacchi_bot.py --self-test
```

## Difficulty Levels

The bot offers these Elo-style levels:

- Elo 400: Novice
- Elo 700: Beginner
- Elo 1000: Casual
- Elo 1300: Intermediate
- Elo 1600: Club
- Elo 1900: Expert
- Elo 2200: Master

These levels are approximate and are implemented by changing search depth and move randomness. They are meant to make the bot feel progressively stronger, not to represent certified Elo ratings.

## Notes

Pawn promotion currently promotes automatically to a queen.

The bot is intentionally lightweight and runs locally without a chess engine such as Stockfish.
