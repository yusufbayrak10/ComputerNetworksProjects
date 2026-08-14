from __future__ import annotations

from collections import deque
from copy import deepcopy
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple


Coord = Tuple[int, int]


@dataclass(frozen=True)
class MoveResult:
    ok: bool
    error: Optional[str] = None
    captured: int = 0


class GoGame:
    EMPTY = 0
    BLACK = 1
    WHITE = 2

    BOARD_SIZE = 9

    def __init__(self) -> None:
        self.reset_game()

    def reset_game(self) -> None:
        self.board: List[List[int]] = [
            [self.EMPTY for _ in range(self.BOARD_SIZE)] for _ in range(self.BOARD_SIZE)
        ]
        self.current_player: int = self.BLACK
        self.consecutive_passes: int = 0
        self.game_over: bool = False
        self.last_move: Optional[Coord] = None

    def make_move(self, row: int, col: int, player: int) -> MoveResult:
        if self.game_over:
            return MoveResult(False, "Game is over. Please restart to play again.")
        if player != self.current_player:
            return MoveResult(False, "Not your turn.")

        valid, err = self.is_valid_move(row, col, player)
        if not valid:
            return MoveResult(False, err or "Invalid move.")

        self.board[row][col] = player
        self.last_move = (row, col)
        self.consecutive_passes = 0

        captured = self.remove_captured_stones(row, col, player)

        self.current_player = self._opponent(player)
        return MoveResult(True, None, captured=captured)

    def is_valid_move(self, row: int, col: int, player: int) -> Tuple[bool, Optional[str]]:
        if not self._in_bounds(row, col):
            return False, "Move is out of bounds."
        if self.board[row][col] != self.EMPTY:
            return False, "This point is already occupied."
        if player not in (self.BLACK, self.WHITE):
            return False, "Unknown player."

        # Simulate to reject suicide. (No ko rule implemented for simplicity.)
        sim = deepcopy(self)
        sim.board[row][col] = player
        sim.remove_captured_stones(row, col, player)
        group = sim.get_group(row, col)
        liberties = sim.get_liberties(group)
        if len(liberties) == 0:
            return False, "Suicide move is not allowed."

        return True, None

    def get_group(self, row: int, col: int) -> Set[Coord]:
        if not self._in_bounds(row, col):
            return set()
        color = self.board[row][col]
        if color == self.EMPTY:
            return set()

        visited: Set[Coord] = set()
        q: deque[Coord] = deque()
        q.append((row, col))
        visited.add((row, col))

        while q:
            r, c = q.popleft()
            for nr, nc in self._neighbors(r, c):
                if (nr, nc) in visited:
                    continue
                if self.board[nr][nc] == color:
                    visited.add((nr, nc))
                    q.append((nr, nc))

        return visited

    def get_liberties(self, group: Set[Coord]) -> Set[Coord]:
        liberties: Set[Coord] = set()
        for r, c in group:
            for nr, nc in self._neighbors(r, c):
                if self.board[nr][nc] == self.EMPTY:
                    liberties.add((nr, nc))
        return liberties

    def remove_captured_stones(self, last_row: int, last_col: int, player: int) -> int:
        opponent = self._opponent(player)
        removed_total = 0

        # Only opponent groups adjacent to the new stone can become captured.
        checked_groups: Set[Coord] = set()
        for nr, nc in self._neighbors(last_row, last_col):
            if self.board[nr][nc] != opponent:
                continue
            if (nr, nc) in checked_groups:
                continue

            group = self.get_group(nr, nc)
            checked_groups |= group
            liberties = self.get_liberties(group)
            if len(liberties) == 0:
                for gr, gc in group:
                    self.board[gr][gc] = self.EMPTY
                removed_total += len(group)

        return removed_total

    def pass_turn(self, player: int) -> Tuple[bool, Optional[str]]:
        if self.game_over:
            return False, "Game is over. Please restart to play again."
        if player != self.current_player:
            return False, "Not your turn."

        self.consecutive_passes += 1
        self.last_move = None
        if self.consecutive_passes >= 2:
            self.game_over = True
            return True, None

        self.current_player = self._opponent(player)
        return True, None

    def get_score(self) -> Dict[str, int]:
        stones_black = 0
        stones_white = 0
        for r in range(self.BOARD_SIZE):
            for c in range(self.BOARD_SIZE):
                if self.board[r][c] == self.BLACK:
                    stones_black += 1
                elif self.board[r][c] == self.WHITE:
                    stones_white += 1

        territory = self._compute_territory()
        terr_black = territory["BLACK"]
        terr_white = territory["WHITE"]

        # Chinese Rules (area) scoring (basit):
        # Final score = living stones on board + surrounded empty territory points.
        # Captured stones are NOT added directly; they only matter if their removal creates territory.
        return {"BLACK": stones_black + terr_black, "WHITE": stones_white + terr_white}

    def get_winner(self) -> str:
        score = self.get_score()
        if score["BLACK"] > score["WHITE"]:
            return "BLACK"
        if score["WHITE"] > score["BLACK"]:
            return "WHITE"
        return "DRAW"

    def serialize_state(self) -> Dict:
        score = self.get_score()
        return {
            "board_size": self.BOARD_SIZE,
            "board": self.board,
            "current_player": "BLACK" if self.current_player == self.BLACK else "WHITE",
            "consecutive_passes": self.consecutive_passes,
            "game_over": self.game_over,
            "score": score,
            "winner": self.get_winner() if self.game_over else None,
        }

    def _in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.BOARD_SIZE and 0 <= col < self.BOARD_SIZE

    def _neighbors(self, row: int, col: int) -> List[Coord]:
        n: List[Coord] = []
        if row - 1 >= 0:
            n.append((row - 1, col))
        if row + 1 < self.BOARD_SIZE:
            n.append((row + 1, col))
        if col - 1 >= 0:
            n.append((row, col - 1))
        if col + 1 < self.BOARD_SIZE:
            n.append((row, col + 1))
        return n

    def _opponent(self, player: int) -> int:
        return self.WHITE if player == self.BLACK else self.BLACK

    def _compute_territory(self) -> Dict[str, int]:
        """
        Basit territory hesaplama:
        - Boş bölgeleri (connected empty regions) flood-fill ile bulur.
        - Bölgenin komşu sınır taşları sadece tek renkten oluşuyorsa o renge territory yazar.
        - Her iki renk ile temas eden (dame) bölgeler puan getirmez.
        """
        visited: Set[Coord] = set()
        terr_black = 0
        terr_white = 0

        for r in range(self.BOARD_SIZE):
            for c in range(self.BOARD_SIZE):
                if self.board[r][c] != self.EMPTY or (r, c) in visited:
                    continue

                region: Set[Coord] = set()
                border_colors: Set[int] = set()
                q: deque[Coord] = deque()
                q.append((r, c))
                visited.add((r, c))

                while q:
                    cr, cc = q.popleft()
                    region.add((cr, cc))
                    for nr, nc in self._neighbors(cr, cc):
                        v = self.board[nr][nc]
                        if v == self.EMPTY:
                            if (nr, nc) not in visited:
                                visited.add((nr, nc))
                                q.append((nr, nc))
                        else:
                            border_colors.add(v)

                if border_colors == {self.BLACK}:
                    terr_black += len(region)
                elif border_colors == {self.WHITE}:
                    terr_white += len(region)

        return {"BLACK": terr_black, "WHITE": terr_white}

