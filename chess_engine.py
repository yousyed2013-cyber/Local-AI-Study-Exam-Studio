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
    100% self-contained, zero-CDN HTML/CSS/JS Matrix chessboard with drag-and-drop,
    click-to-move, legal target dots, and native parent DOM Streamlit bridge.
    """
    piece_map = {}
    for sq, piece in board.piece_map().items():
        sq_name = chess.square_name(sq)
        prefix = "w" if piece.color == chess.WHITE else "b"
        piece_map[sq_name] = prefix + piece.symbol().upper()

    legal_ucis = [m.uci() for m in board.legal_moves]
    last_move = board.peek().uci() if board.move_stack else ""
    check_sq = chess.square_name(board.king(board.turn)) if board.is_check() and board.king(board.turn) is not None else ""
    turn_str = "white" if board.turn == chess.WHITE else "black"
    can_move = (not board.is_game_over()) and (turn_str == player_color)

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; user-select: none; }}
  body {{
    margin: 0;
    padding: 6px;
    background: transparent;
    display: flex;
    justify-content: center;
    align-items: center;
    font-family: 'JetBrains Mono', monospace;
  }}
  #board {{
    display: grid;
    grid-template-columns: repeat(8, 52px);
    grid-template-rows: repeat(8, 52px);
    border: 2px solid #00FF41;
    box-shadow: 0 0 18px rgba(0, 255, 65, 0.30);
    border-radius: 3px;
    background: #050805;
  }}
  .sq {{
    width: 52px;
    height: 52px;
    display: flex;
    justify-content: center;
    align-items: center;
    position: relative;
    font-size: 36px;
    line-height: 1;
    cursor: pointer;
    transition: background-color 0.1s ease;
  }}
  .light {{ background-color: #19451E; }}
  .dark {{ background-color: #071207; }}
  .last-move {{
    box-shadow: inset 0 0 0 3px #00FF41;
    background-color: rgba(0, 255, 65, 0.25) !important;
  }}
  .selected {{
    box-shadow: inset 0 0 0 3px #FFD600 !important;
    background-color: rgba(255, 214, 0, 0.20) !important;
  }}
  .in-check {{
    background-color: rgba(255, 40, 40, 0.45) !important;
    box-shadow: inset 0 0 0 3px #FF3B3B !important;
  }}
  .legal-dot::after {{
    content: "";
    width: 14px;
    height: 14px;
    border-radius: 50%;
    background: rgba(0, 255, 65, 0.65);
    box-shadow: 0 0 8px #00FF41;
    position: absolute;
    pointer-events: none;
  }}
  .legal-capture {{
    box-shadow: inset 0 0 0 3px #00E5FF !important;
  }}
  .piece-w {{
    color: #E8FFF0;
    text-shadow: 0 0 6px #00FF41, 0 2px 3px #000000;
  }}
  .piece-b {{
    color: #00FF41;
    text-shadow: 0 0 8px rgba(0, 255, 65, 0.7), 0 2px 3px #000000;
  }}
  .coord-rank {{
    position: absolute;
    top: 2px;
    left: 3px;
    font-size: 9px;
    color: #00A82B;
    pointer-events: none;
  }}
  .coord-file {{
    position: absolute;
    bottom: 1px;
    right: 3px;
    font-size: 9px;
    color: #00A82B;
    pointer-events: none;
  }}
</style>
</head>
<body>
<div id="board"></div>
<script>
  const pieces = {json.dumps(piece_map)};
  const legalMoves = {json.dumps(legal_ucis)};
  const playerColor = {json.dumps(player_color)};
  const canMove = {json.dumps(can_move)};
  const lastMove = {json.dumps(last_move)};
  const checkSq = {json.dumps(check_sq)};
  const moveCount = {move_count};

  const GLYPHS = {{
    wK: '♔', wQ: '♕', wR: '♖', wB: '♗', wN: '♘', wP: '♙',
    bK: '♚', bQ: '♛', bR: '♜', bB: '♝', bN: '♞', bP: '♟'
  }};

  const files = playerColor === 'white'
    ? ['a','b','c','d','e','f','g','h']
    : ['h','g','f','e','d','c','b','a'];
  const ranks = playerColor === 'white'
    ? ['8','7','6','5','4','3','2','1']
    : ['1','2','3','4','5','6','7','8'];

  let selectedSq = null;
  let dragFromSq = null;

  function submitMove(uci) {{
    const parentDoc = window.parent.document;
    const input = parentDoc.querySelector('input[aria-label="CHESS_UCI_BRIDGE"]');
    const btn = Array.from(parentDoc.querySelectorAll('button')).find(
      b => b.innerText.trim() === 'EXEC_CHESS_MOVE'
    );
    if (input && btn) {{
      const nativeSetter = Object.getOwnPropertyDescriptor(
        window.parent.HTMLInputElement.prototype, 'value'
      ).set;
      nativeSetter.call(input, uci + ':' + Date.now());
      input.dispatchEvent(new Event('input', {{ bubbles: true }}));
      setTimeout(() => btn.click(), 40);
    }}
  }}

  function getLegalTargets(fromSq) {{
    const targets = new Map();
    for (const uci of legalMoves) {{
      if (uci.startsWith(fromSq)) {{
        const toSq = uci.slice(2, 4);
        if (!targets.has(toSq) || uci.endsWith('q')) {{
          targets.set(toSq, uci);
        }}
      }}
    }}
    return targets;
  }}

  function isOwnPiece(sq) {{
    const p = pieces[sq];
    if (!p) return false;
    return (playerColor === 'white' && p.startsWith('w')) ||
           (playerColor === 'black' && p.startsWith('b'));
  }}

  function renderBoard() {{
    const boardEl = document.getElementById('board');
    boardEl.innerHTML = '';
    const legalTargets = selectedSq ? getLegalTargets(selectedSq) : new Map();

    for (let r = 0; r < 8; r++) {{
      for (let c = 0; c < 8; c++) {{
        const sqName = files[c] + ranks[r];
        const fileIdx = 'abcdefgh'.indexOf(files[c]);
        const rankIdx = parseInt(ranks[r], 10) - 1;
        const isLight = (fileIdx + rankIdx) % 2 === 1;

        const sqEl = document.createElement('div');
        sqEl.className = 'sq ' + (isLight ? 'light' : 'dark');
        sqEl.dataset.sq = sqName;

        if (lastMove && (lastMove.slice(0, 2) === sqName || lastMove.slice(2, 4) === sqName)) {{
          sqEl.classList.add('last-move');
        }}
        if (checkSq === sqName) {{
          sqEl.classList.add('in-check');
        }}
        if (selectedSq === sqName) {{
          sqEl.classList.add('selected');
        }}
        if (legalTargets.has(sqName)) {{
          if (pieces[sqName]) {{
            sqEl.classList.add('legal-capture');
          }} else {{
            sqEl.classList.add('legal-dot');
          }}
        }}

        if (c === 0) {{
          const rLbl = document.createElement('span');
          rLbl.className = 'coord-rank';
          rLbl.textContent = ranks[r];
          sqEl.appendChild(rLbl);
        }}
        if (r === 7) {{
          const fLbl = document.createElement('span');
          fLbl.className = 'coord-file';
          fLbl.textContent = files[c];
          sqEl.appendChild(fLbl);
        }}

        const pCode = pieces[sqName];
        if (pCode) {{
          const span = document.createElement('span');
          span.textContent = GLYPHS[pCode];
          span.className = pCode.startsWith('w') ? 'piece-w' : 'piece-b';
          if (canMove && isOwnPiece(sqName)) {{
            span.draggable = true;
            span.addEventListener('dragstart', (e) => {{
              e.dataTransfer.setData('text/plain', sqName);
              dragFromSq = sqName;
              selectedSq = sqName;
            }});
          }}
          sqEl.appendChild(span);
        }}

        sqEl.addEventListener('dragover', (e) => e.preventDefault());
        sqEl.addEventListener('drop', (e) => {{
          e.preventDefault();
          const fromSq = e.dataTransfer.getData('text/plain') || dragFromSq;
          if (!canMove || !fromSq) return;
          const targets = getLegalTargets(fromSq);
          const uci = targets.get(sqName);
          dragFromSq = null;
          selectedSq = null;
          if (uci) submitMove(uci);
          else renderBoard();
        }});

        sqEl.addEventListener('click', () => {{
          if (!canMove) return;
          if (selectedSq && legalTargets.has(sqName)) {{
            const uci = legalTargets.get(sqName);
            selectedSq = null;
            submitMove(uci);
            return;
          }}
          if (selectedSq === sqName) {{
            selectedSq = null;
          }} else if (isOwnPiece(sqName)) {{
            selectedSq = sqName;
          }} else {{
            selectedSq = null;
          }}
          renderBoard();
        }});

        boardEl.appendChild(sqEl);
      }}
    }}
  }}

  renderBoard();
</script>
</body>
</html>
"""
