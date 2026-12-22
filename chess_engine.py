import json
import chess

PIECE_VALUES = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20000,
}

PAWN_PST = [
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10,-20,-20, 10, 10,  5,
     5, -5,-10,  0,  0,-10, -5,  5,
     0,  0,  0, 20, 20,  0,  0,  0,
     5,  5, 10, 25, 25, 10,  5,  5,
    10, 10, 20, 30, 30, 20, 10, 10,
    50, 50, 50, 50, 50, 50, 50, 50,
     0,  0,  0,  0,  0,  0,  0,  0,
]

KNIGHT_PST = [
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
]

BISHOP_PST = [
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
]

ROOK_PST = [
     0,  0,  0,  5,  5,  0,  0,  0,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     5, 10, 10, 10, 10, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
]

QUEEN_PST = [
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -10,  5,  5,  5,  5,  5,  0,-10,
      0,  0,  5,  5,  5,  5,  0, -5,
     -5,  0,  5,  5,  5,  5,  0, -5,
    -10,  0,  5,  5,  5,  5,  0,-10,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
]

KING_PST = [
     20, 30, 10,  0,  0, 10, 30, 20,
     20, 20,  0,  0,  0,  0, 20, 20,
    -10,-20,-20,-20,-20,-20,-20,-10,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
]

PST_MAP = {
    chess.PAWN: PAWN_PST,
    chess.KNIGHT: KNIGHT_PST,
    chess.BISHOP: BISHOP_PST,
    chess.ROOK: ROOK_PST,
    chess.QUEEN: QUEEN_PST,
    chess.KING: KING_PST,
}

def evaluate_board(board: chess.Board) -> int:
    """Static evaluation from White's perspective (+ favors White, - favors Black)."""
    if board.is_checkmate():
        return -99999 if board.turn == chess.WHITE else 99999
    if board.is_stalemate() or board.is_insufficient_material() or board.can_claim_draw():
        return 0

    score = 0
    for sq, piece in board.piece_map().items():
        val = PIECE_VALUES[piece.piece_type]
        pst_idx = sq if piece.color == chess.WHITE else chess.square_mirror(sq)
        pos_bonus = PST_MAP[piece.piece_type][pst_idx]
        if piece.color == chess.WHITE:
            score += val + pos_bonus
        else:
            score -= val + pos_bonus
    return score

def ordered_moves(board: chess.Board) -> list[chess.Move]:
    """Orders captures and promotions first to maximize Alpha-Beta pruning speed."""
    def move_priority(m: chess.Move) -> int:
        p = 0
        if board.is_capture(m):
            p += 10
        if m.promotion:
            p += 9
        return p
    return sorted(board.legal_moves, key=move_priority, reverse=True)

def minimax(board: chess.Board, depth: int, alpha: int, beta: int, maximizing: bool) -> int:
    if depth == 0 or board.is_game_over():
        return evaluate_board(board)

    if maximizing:
        max_eval = -100000
        for move in ordered_moves(board):
            board.push(move)
            ev = minimax(board, depth - 1, alpha, beta, False)
            board.pop()
            if ev > max_eval:
                max_eval = ev
            if ev > alpha:
                alpha = ev
            if beta <= alpha:
                break
        return max_eval
    else:
        min_eval = 100000
        for move in ordered_moves(board):
            board.push(move)
            ev = minimax(board, depth - 1, alpha, beta, True)
            board.pop()
            if ev < min_eval:
                min_eval = ev
            if ev < beta:
                beta = ev
            if beta <= alpha:
                break
        return min_eval

def choose_best_move(board: chess.Board, depth: int = 2) -> tuple[chess.Move | None, int]:
    """Finds the strongest move for the side to move using Alpha-Beta search."""
    maximizing = board.turn == chess.WHITE
    best_move = None
    best_score = -100000 if maximizing else 100000
    alpha = -100000
    beta = 100000

    for move in ordered_moves(board):
        board.push(move)
        score = minimax(board, depth - 1, alpha, beta, not maximizing)
        board.pop()

        if maximizing:
            if score > best_score:
                best_score = score
                best_move = move
            if score > alpha:
                alpha = score
        else:
            if score < best_score:
                best_score = score
                best_move = move
            if score < beta:
                beta = score

    return best_move, best_score

def build_interactive_board_html(board: chess.Board, player_color: str = "white", move_count: int = 0) -> str:
    """
    Builds a drag-and-drop & click-to-move HTML/JS chessboard styled in Matrix green phosphor.
    When the user makes a legal move with their cursor, it sends ?chess_move=<uci>&n=<count> to Streamlit.
    """
    fen = board.fen()
    legal_ucis = [m.uci() for m in board.legal_moves]
    last_move = board.peek().uci() if board.move_stack else ""
    turn_str = "white" if board.turn == chess.WHITE else "black"
    can_move = (not board.is_game_over()) and (turn_str == player_color)

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<link rel="stylesheet" href="https://cloudflare.com" />
<style>
  body {{
    margin: 0;
    padding: 4px;
    background: transparent;
    display: flex;
    justify-content: center;
    align-items: center;
    font-family: 'JetBrains Mono', monospace;
  }}
  #board {{
    width: 430px;
    border: 2px solid #00FF41;
    box-shadow: 0 0 18px rgba(0, 255, 65, 0.28);
    border-radius: 3px;
  }}
  /* Matrix green phosphor square theme */
  .white-1e1d7 {{
    background-color: #18421D !important;
    color: #00FF41 !important;
  }}
  .black-3c85d {{
    background-color: #071207 !important;
    color: #00FF41 !important;
  }}
  .highlight-last {{
    box-shadow: inset 0 0 0 3px #00FF41 !important;
    background-color: rgba(0, 255, 65, 0.24) !important;
  }}
  .highlight-selected {{
    box-shadow: inset 0 0 0 3px #FFD600 !important;
  }}
</style>
</head>
<body>
<div id="board"></div>
<script src="https://cloudflare.com"></script>
<script src="https://cloudflare.com"></script>
<script>
  const fen = {json.dumps(fen)};
  const legalMoves = new Set({json.dumps(legal_ucis)});
  const playerColor = {json.dumps(player_color)};
  const canMove = {json.dumps(can_move)};
  const lastMove = {json.dumps(last_move)};
  const moveCount = {move_count};

  let selectedSquare = null;

  function submitMove(uci) {{
    const url = new URL(window.parent.location.href);
    url.searchParams.set('chess_move', uci);
    url.searchParams.set('chess_n', String(moveCount + 1));
    window.parent.location.href = url.toString();
  }}

  function resolveLegalUci(fromSq, toSq) {{
    const base = fromSq + toSq;
    if (legalMoves.has(base)) return base;
    if (legalMoves.has(base + 'q')) return base + 'q'; // Auto-promote to Queen
    return null;
  }}

  function highlightLastMove() {{
    if (lastMove && lastMove.length >= 4) {{
      const s1 = lastMove.slice(0, 2);
      const s2 = lastMove.slice(2, 4);
      $('#board .square-' + s1).addClass('highlight-last');
      $('#board .square-' + s2).addClass('highlight-last');
    }}
  }}

  const board = Chessboard('board', {{
    draggable: canMove,
    position: fen,
    orientation: playerColor,
    pieceTheme: 'https://chessboardjs.com{{piece}}.png',
    onDragStart: function(source, piece) {{
      if (!canMove) return false;
      if (playerColor === 'white' && piece.search(/^b/) !== -1) return false;
      if (playerColor === 'black' && piece.search(/^w/) !== -1) return false;
    }},
    onDrop: function(source, target) {{
      const uci = resolveLegalUci(source, target);
      if (!uci) return 'snapback';
      submitMove(uci);
    }}
  }});

  highlightLastMove();

  // Also support click-to-move (click piece square -> click destination square)
  $('#board').on('click', '.square-55d63', function() {{
    if (!canMove) return;
    const sq = $(this).attr('data-square');
    if (!sq) return;

    if (!selectedSquare) {{
      const pos = board.position();
      const piece = pos[sq];
      if (!piece) return;
      if (playerColor === 'white' && !piece.startsWith('w')) return;
      if (playerColor === 'black' && !piece.startsWith('b')) return;
      selectedSquare = sq;
      $('#board .square-55d63').removeClass('highlight-selected');
      $(this).addClass('highlight-selected');
    }} else if (selectedSquare === sq) {{
      selectedSquare = null;
      $('#board .square-55d63').removeClass('highlight-selected');
    }} else {{
      const uci = resolveLegalUci(selectedSquare, sq);
      selectedSquare = null;
      $('#board .square-55d63').removeClass('highlight-selected');
      if (uci) {{
        submitMove(uci);
      }}
    }}
  }});
</script>
</body>
</html>
"""
