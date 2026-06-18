import argparse
import math
import os
import random
import threading
import time
from dataclasses import dataclass

import chess
import pygame


WIDTH, HEIGHT = 980, 700
BOARD_SIZE = 640
BOARD_LEFT = 24
BOARD_TOP = 30
PANEL_X = 700
FPS = 60

LIGHT = (235, 222, 198)
DARK = (103, 129, 96)
SELECTED = (245, 199, 76)
LEGAL = (116, 185, 129)
LAST_MOVE = (122, 164, 201)
CHECK = (222, 88, 82)
BG_TOP = (222, 229, 237)
BG_BOTTOM = (201, 214, 225)
PANEL = (248, 250, 252)
PANEL_BORDER = (214, 222, 232)
TEXT = (29, 39, 52)
MUTED = (94, 108, 126)
BUTTON = (51, 91, 130)
BUTTON_HOVER = (43, 78, 112)
BUTTON_DISABLED = (149, 161, 176)
BUTTON_ALT = (234, 239, 246)
WHITE_PIECE = (248, 250, 252)
BLACK_PIECE = (25, 31, 40)

UNICODE_PIECES = {
    "P": "♙",
    "N": "♘",
    "B": "♗",
    "R": "♖",
    "Q": "♕",
    "K": "♔",
    "p": "♟",
    "n": "♞",
    "b": "♝",
    "r": "♜",
    "q": "♛",
    "k": "♚",
}

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

DIFFICULTIES = {
    "Elo 400": {"depth": 0, "randomness": 0.90, "label": "Novizio"},
    "Elo 700": {"depth": 1, "randomness": 0.55, "label": "Principiante"},
    "Elo 1000": {"depth": 1, "randomness": 0.30, "label": "Amatoriale"},
    "Elo 1300": {"depth": 2, "randomness": 0.18, "label": "Intermedio"},
    "Elo 1600": {"depth": 2, "randomness": 0.08, "label": "Club"},
    "Elo 1900": {"depth": 3, "randomness": 0.04, "label": "Esperto"},
    "Elo 2200": {"depth": 3, "randomness": 0.01, "label": "Maestro"},
}


@dataclass
class Button:
    rect: pygame.Rect
    label: str
    action: str
    enabled: bool = True

    def draw(self, screen, font, mouse_pos):
        if self.action in ("difficulty", "side"):
            base = BUTTON_ALT
            text_color = TEXT
            border = PANEL_BORDER
        else:
            base = BUTTON
            text_color = (255, 255, 255)
            border = BUTTON

        color = BUTTON_DISABLED
        if self.enabled:
            color = BUTTON_HOVER if self.rect.collidepoint(mouse_pos) and self.action not in ("difficulty", "side") else base
        pygame.draw.rect(screen, color, self.rect, border_radius=7)
        pygame.draw.rect(screen, border, self.rect, width=1, border_radius=7)
        text = font.render(self.label, True, text_color if self.enabled else (255, 255, 255))
        screen.blit(text, text.get_rect(center=self.rect.center))


class ChessApp:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Scacchi contro Bot")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Segoe UI", 20)
        self.small_font = pygame.font.SysFont("Segoe UI", 16)
        self.title_font = pygame.font.SysFont("Segoe UI", 30, bold=True)
        self.piece_font = self._choose_piece_font()

        self.board = chess.Board()
        self.player_color = chess.WHITE
        self.difficulty_names = list(DIFFICULTIES)
        self.difficulty_index = self.difficulty_names.index("Elo 1300")
        self.flipped = False
        self.selected_square = None
        self.legal_targets = set()
        self.last_move = None
        self.bot_thinking = False
        self.pending_bot_move = None
        self.pending_bot_request_id = None
        self.bot_result_ready = False
        self.bot_request_id = 0
        self.bot_delay = 0
        self.error_message = ""
        self.running = True

        self.buttons = [
            Button(pygame.Rect(PANEL_X + 28, 204, 224, 40), "Elo 1300", "difficulty"),
            Button(pygame.Rect(PANEL_X + 28, 254, 224, 40), "Colore: Bianco", "side"),
            Button(pygame.Rect(PANEL_X + 28, 322, 224, 40), "Nuova partita", "new"),
            Button(pygame.Rect(PANEL_X + 28, 372, 224, 40), "Annulla mossa", "undo"),
            Button(pygame.Rect(PANEL_X + 28, 422, 224, 40), "Gira scacchiera", "flip"),
        ]

    def _choose_piece_font(self):
        for name in ("Segoe UI Symbol", "Arial Unicode MS", "Noto Sans Symbols2", "DejaVu Sans"):
            font = pygame.font.SysFont(name, 64)
            if font:
                return font
        return pygame.font.Font(None, 64)

    @property
    def difficulty(self):
        return self.difficulty_names[self.difficulty_index]

    @property
    def difficulty_label(self):
        return DIFFICULTIES[self.difficulty]["label"]

    def run(self):
        while self.running:
            self.handle_events()
            self.apply_pending_bot_move()
            self.draw()
            pygame.display.flip()
            self.clock.tick(FPS)
        pygame.quit()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.handle_key(event.key)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.handle_click(event.pos)

    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_n:
            self.new_game()
        elif key == pygame.K_u:
            self.undo_move()
        elif key == pygame.K_f:
            self.flip_board()

    def handle_click(self, pos):
        for button in self.buttons:
            if button.enabled and button.rect.collidepoint(pos):
                self.handle_button(button.action)
                return

        if self.bot_thinking or self.board.is_game_over() or self.board.turn != self.player_color:
            return
        if not pygame.Rect(BOARD_LEFT, BOARD_TOP, BOARD_SIZE, BOARD_SIZE).collidepoint(pos):
            return

        square = self.square_from_pos(pos)
        piece = self.board.piece_at(square)
        if self.selected_square is None:
            if piece and piece.color == self.player_color:
                self.select_square(square)
            return

        move = self.build_move(self.selected_square, square)
        if move in self.board.legal_moves:
            self.play_move(move)
            self.start_bot_move()
        elif piece and piece.color == self.player_color:
            self.select_square(square)
        else:
            self.clear_selection()

    def handle_button(self, action):
        if action == "difficulty":
            self.difficulty_index = (self.difficulty_index + 1) % len(self.difficulty_names)
            self.buttons[0].label = self.difficulty
        elif action == "side":
            self.player_color = not self.player_color
            side = "Bianco" if self.player_color == chess.WHITE else "Nero"
            self.buttons[1].label = f"Colore: {side}"
            self.new_game()
        elif action == "new":
            self.new_game()
        elif action == "undo":
            self.undo_move()
        elif action == "flip":
            self.flip_board()

    def new_game(self):
        self.board.reset()
        self.clear_selection()
        self.last_move = None
        self.bot_thinking = False
        self.pending_bot_move = None
        self.pending_bot_request_id = None
        self.bot_result_ready = False
        self.bot_request_id += 1
        self.error_message = ""
        self.flipped = self.player_color == chess.BLACK
        if self.board.turn != self.player_color:
            self.start_bot_move()

    def undo_move(self):
        if self.bot_thinking:
            return
        if self.board.move_stack:
            self.board.pop()
        if self.board.move_stack and self.board.turn != self.player_color:
            self.board.pop()
        self.last_move = self.board.peek() if self.board.move_stack else None
        self.clear_selection()

    def flip_board(self):
        self.flipped = not self.flipped

    def select_square(self, square):
        self.selected_square = square
        self.legal_targets = {m.to_square for m in self.board.legal_moves if m.from_square == square}

    def clear_selection(self):
        self.selected_square = None
        self.legal_targets = set()

    def build_move(self, from_square, to_square):
        promotion = None
        piece = self.board.piece_at(from_square)
        if piece and piece.piece_type == chess.PAWN and chess.square_rank(to_square) in (0, 7):
            promotion = chess.QUEEN
        return chess.Move(from_square, to_square, promotion=promotion)

    def play_move(self, move):
        self.board.push(move)
        self.last_move = move
        self.clear_selection()

    def start_bot_move(self):
        if self.board.is_game_over() or self.board.turn == self.player_color:
            return
        self.bot_thinking = True
        self.bot_result_ready = False
        self.bot_delay = random.uniform(0.5, 3.5)
        self.bot_request_id += 1
        request_id = self.bot_request_id
        snapshot = self.board.copy()
        threading.Thread(target=self.bot_worker, args=(snapshot, self.difficulty, request_id, self.bot_delay), daemon=True).start()

    def bot_worker(self, board, difficulty, request_id, delay):
        move = None
        try:
            move = choose_bot_move(board, difficulty)
            time.sleep(delay)
        except Exception as exc:
            self.error_message = f"Errore bot: {exc}"
        finally:
            self.pending_bot_move = move
            self.pending_bot_request_id = request_id
            self.bot_result_ready = True

    def apply_pending_bot_move(self):
        if not self.bot_thinking or not self.bot_result_ready:
            return
        if self.pending_bot_request_id != self.bot_request_id:
            self.pending_bot_move = None
            self.pending_bot_request_id = None
            self.bot_result_ready = False
            return
        move = self.pending_bot_move
        self.pending_bot_move = None
        self.pending_bot_request_id = None
        self.bot_result_ready = False
        if move is not None and move in self.board.legal_moves:
            self.play_move(move)
        self.bot_thinking = False

    def draw(self):
        self.draw_background()
        self.draw_board()
        self.draw_panel()

    def draw_background(self):
        for y in range(HEIGHT):
            t = y / max(1, HEIGHT - 1)
            color = (
                int(BG_TOP[0] * (1 - t) + BG_BOTTOM[0] * t),
                int(BG_TOP[1] * (1 - t) + BG_BOTTOM[1] * t),
                int(BG_TOP[2] * (1 - t) + BG_BOTTOM[2] * t),
            )
            pygame.draw.line(self.screen, color, (0, y), (WIDTH, y))
        pygame.draw.rect(
            self.screen,
            (171, 185, 202),
            pygame.Rect(BOARD_LEFT + 8, BOARD_TOP + 10, BOARD_SIZE, BOARD_SIZE),
            border_radius=14,
        )

    def draw_board(self):
        square_size = BOARD_SIZE // 8
        board_top = BOARD_TOP
        for row in range(8):
            for col in range(8):
                square = self.square_at(row, col)
                rect = pygame.Rect(
                    BOARD_LEFT + col * square_size,
                    board_top + row * square_size,
                    square_size,
                    square_size,
                )
                color = LIGHT if (row + col) % 2 == 0 else DARK

                if self.last_move and square in (self.last_move.from_square, self.last_move.to_square):
                    color = LAST_MOVE
                if square == self.selected_square:
                    color = SELECTED
                elif square in self.legal_targets:
                    color = LEGAL
                if self.board.is_check() and square == self.board.king(self.board.turn):
                    color = CHECK

                pygame.draw.rect(self.screen, color, rect)
                piece = self.board.piece_at(square)
                if piece:
                    self.draw_piece(piece, rect)

        self.draw_coordinates(square_size, board_top)
        pygame.draw.rect(
            self.screen,
            (57, 71, 86),
            pygame.Rect(BOARD_LEFT, board_top, BOARD_SIZE, BOARD_SIZE),
            width=3,
            border_radius=4,
        )

    def draw_piece(self, piece, rect):
        symbol = UNICODE_PIECES[piece.symbol()]
        fill = WHITE_PIECE if piece.color == chess.WHITE else BLACK_PIECE
        shadow = (75, 85, 99) if piece.color == chess.WHITE else (241, 245, 249)
        text_shadow = self.piece_font.render(symbol, True, shadow)
        text = self.piece_font.render(symbol, True, fill)
        self.screen.blit(text_shadow, text_shadow.get_rect(center=(rect.centerx + 2, rect.centery + 2)))
        self.screen.blit(text, text.get_rect(center=rect.center))

    def draw_coordinates(self, square_size, board_top):
        files = "abcdefgh"
        for i in range(8):
            file_label = files[7 - i] if self.flipped else files[i]
            rank_label = str(i + 1) if self.flipped else str(8 - i)
            file_text = self.small_font.render(file_label, True, TEXT)
            rank_text = self.small_font.render(rank_label, True, TEXT)
            self.screen.blit(file_text, (BOARD_LEFT + i * square_size + 7, board_top + BOARD_SIZE - 22))
            self.screen.blit(rank_text, (BOARD_LEFT + 6, board_top + i * square_size + 5))

    def draw_panel(self):
        panel_rect = pygame.Rect(PANEL_X, 18, WIDTH - PANEL_X - 20, HEIGHT - 36)
        pygame.draw.rect(self.screen, PANEL, panel_rect, border_radius=12)
        pygame.draw.rect(self.screen, PANEL_BORDER, panel_rect, width=1, border_radius=12)
        mouse_pos = pygame.mouse.get_pos()
        self.blit_text("Scacchi", self.title_font, TEXT, PANEL_X + 28, 36)
        self.blit_text("contro bot", self.small_font, MUTED, PANEL_X + 31, 70)

        status_rect = pygame.Rect(PANEL_X + 28, 102, 224, 76)
        pygame.draw.rect(self.screen, (255, 255, 255), status_rect, border_radius=8)
        pygame.draw.rect(self.screen, PANEL_BORDER, status_rect, width=1, border_radius=8)
        self.blit_wrapped(self.status_text(), self.font, TEXT, status_rect.x + 12, status_rect.y + 12, 200, 24)

        self.blit_text(f"{self.difficulty_label} - {self.difficulty}", self.small_font, MUTED, PANEL_X + 30, 182)

        self.buttons[3].enabled = bool(self.board.move_stack) and not self.bot_thinking
        for button in self.buttons:
            button.draw(self.screen, self.font, mouse_pos)

        self.blit_text("Mosse", self.font, TEXT, PANEL_X + 28, 490)
        self.draw_move_log()
        if self.error_message:
            self.blit_wrapped(self.error_message, self.small_font, CHECK, PANEL_X + 28, 638, 220, 20)

    def draw_move_log(self):
        log_rect = pygame.Rect(PANEL_X + 28, 520, 224, 100)
        pygame.draw.rect(self.screen, (255, 255, 255), log_rect, border_radius=7)
        pygame.draw.rect(self.screen, (226, 232, 240), log_rect, 1, border_radius=7)
        moves = self.format_moves().splitlines()[-5:]
        y = log_rect.y + 10
        for line in moves:
            self.blit_text(line, self.small_font, MUTED, log_rect.x + 10, y)
            y += 17

    def status_text(self):
        if self.bot_thinking:
            return "Il bot riflette sulla mossa..."
        if self.board.is_checkmate():
            winner = "Nero" if self.board.turn == chess.WHITE else "Bianco"
            return f"Scacco matto. Vince il {winner}."
        if self.board.is_stalemate():
            return "Stallo. Pareggio."
        if self.board.is_insufficient_material():
            return "Pareggio per materiale insufficiente."
        if self.board.is_seventyfive_moves():
            return "Pareggio per regola delle 75 mosse."
        if self.board.is_fivefold_repetition():
            return "Pareggio per ripetizione."
        turn = "Bianco" if self.board.turn == chess.WHITE else "Nero"
        suffix = " - scacco!" if self.board.is_check() else ""
        return f"Tocca al {turn}{suffix}"

    def format_moves(self):
        temp = chess.Board()
        lines = []
        for move in self.board.move_stack:
            san = temp.san(move)
            if temp.turn == chess.WHITE:
                lines.append(f"{temp.fullmove_number:>2}. {san}")
            elif lines:
                lines[-1] += f"  {san}"
            else:
                lines.append(f"{temp.fullmove_number:>2}. ... {san}")
            temp.push(move)
        return "\n".join(lines)

    def blit_text(self, text, font, color, x, y):
        self.screen.blit(font.render(text, True, color), (x, y))

    def blit_wrapped(self, text, font, color, x, y, max_width, line_height):
        words = text.split()
        line = ""
        for word in words:
            candidate = f"{line} {word}".strip()
            if font.size(candidate)[0] <= max_width:
                line = candidate
            else:
                self.blit_text(line, font, color, x, y)
                y += line_height
                line = word
        if line:
            self.blit_text(line, font, color, x, y)

    def square_from_pos(self, pos):
        col = (pos[0] - BOARD_LEFT) // (BOARD_SIZE // 8)
        row = (pos[1] - BOARD_TOP) // (BOARD_SIZE // 8)
        return self.square_at(row, col)

    def square_at(self, row, col):
        if self.flipped:
            return chess.square(7 - col, row)
        return chess.square(col, 7 - row)


def choose_bot_move(board, difficulty_name):
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        return None

    settings = DIFFICULTIES.get(difficulty_name, DIFFICULTIES["Elo 1300"])
    if settings["depth"] == 0 or random.random() < settings["randomness"]:
        return random.choice(legal_moves)

    maximizing = board.turn == chess.WHITE
    best_score = -math.inf if maximizing else math.inf
    best_moves = []

    for move in ordered_moves(board):
        board.push(move)
        score = minimax(board, settings["depth"] - 1, -math.inf, math.inf, not maximizing)
        board.pop()
        if maximizing and score > best_score:
            best_score = score
            best_moves = [move]
        elif not maximizing and score < best_score:
            best_score = score
            best_moves = [move]
        elif score == best_score:
            best_moves.append(move)

    return random.choice(best_moves)


def minimax(board, depth, alpha, beta, maximizing):
    if depth == 0 or board.is_game_over():
        return evaluate(board)

    if maximizing:
        value = -math.inf
        for move in ordered_moves(board):
            board.push(move)
            value = max(value, minimax(board, depth - 1, alpha, beta, False))
            board.pop()
            alpha = max(alpha, value)
            if alpha >= beta:
                break
        return value

    value = math.inf
    for move in ordered_moves(board):
        board.push(move)
        value = min(value, minimax(board, depth - 1, alpha, beta, True))
        board.pop()
        beta = min(beta, value)
        if alpha >= beta:
            break
    return value


def ordered_moves(board):
    moves = list(board.legal_moves)
    random.shuffle(moves)
    return sorted(moves, key=lambda move: move_score_hint(board, move), reverse=True)


def move_score_hint(board, move):
    score = 0
    if board.is_capture(move):
        captured = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        if captured and attacker:
            score += 10 * PIECE_VALUES[captured.piece_type] - PIECE_VALUES[attacker.piece_type]
    if move.promotion:
        score += PIECE_VALUES[move.promotion]
    board.push(move)
    if board.is_check():
        score += 50
    board.pop()
    return score


def evaluate(board):
    if board.is_checkmate():
        return -100000 if board.turn == chess.WHITE else 100000
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    for square, piece in board.piece_map().items():
        value = PIECE_VALUES[piece.piece_type] + center_bonus(square, piece)
        score += value if piece.color == chess.WHITE else -value

    if board.has_kingside_castling_rights(chess.WHITE):
        score += 20
    if board.has_queenside_castling_rights(chess.WHITE):
        score += 20
    if board.has_kingside_castling_rights(chess.BLACK):
        score -= 20
    if board.has_queenside_castling_rights(chess.BLACK):
        score -= 20
    return score


def center_bonus(square, piece):
    file_index = chess.square_file(square)
    rank_index = chess.square_rank(square)
    distance = abs(file_index - 3.5) + abs(rank_index - 3.5)
    bonus = max(0, 14 - int(distance * 4))
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.QUEEN):
        return bonus
    if piece.piece_type == chess.PAWN:
        advance = rank_index if piece.color == chess.WHITE else 7 - rank_index
        return bonus // 2 + advance * 2
    return 0


def run_self_test():
    board = chess.Board()
    for level in DIFFICULTIES:
        move = choose_bot_move(board, level)
        assert move in board.legal_moves, level

    board.push_san("e4")
    board.push_san("e5")
    board.push_san("Qh5")
    response = choose_bot_move(board, "Elo 1300")
    assert response in board.legal_moves

    mate = chess.Board()
    for san in ("f3", "e5", "g4", "Qh4#"):
        mate.push_san(san)
    assert mate.is_checkmate()
    assert evaluate(mate) < 0

    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    app = ChessApp()
    app.draw()
    pygame.quit()
    return "Self-test completato: bot, regole e rendering pygame funzionano."


def main():
    parser = argparse.ArgumentParser(description="Scacchi con interfaccia grafica e bot.")
    parser.add_argument("--self-test", action="store_true", help="Esegue controlli rapidi senza aprire la finestra.")
    args = parser.parse_args()

    if args.self_test:
        print(run_self_test())
        return

    ChessApp().run()


if __name__ == "__main__":
    main()
