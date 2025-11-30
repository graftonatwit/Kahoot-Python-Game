import socket
import threading

HOST = "0.0.0.0"
PORT = 50007

class Player:
    def __init__(self, name, conn, addr):
        self.name = name
        self.conn = conn
        self.addr = addr
        self.in_f = conn.makefile("r", encoding="utf-8", newline="\n")
        self.out_f = conn.makefile("w", encoding="utf-8", newline="\n")
        self.score = 0
        self.active = True

    def send_line(self, text: str):
        """Safely send a single line of text to this player."""
        if not self.active:
            return
        try:
            self.out_f.write(text + "\n")
            self.out_f.flush()
        except OSError:
            self.active = False

    def close(self):
        """Close all resources associated with this player."""
        self.active = False
        try:
            self.in_f.close()
        except OSError:
            pass
        try:
            self.out_f.close()
        except OSError:
            pass
        try:
            self.conn.close()
        except OSError:
            pass

QUESTION_BANK = [
    {
        "text": "What is the capital of France?",
        "choices": ["Berlin", "Madrid", "Paris", "Rome"],
        "answer": "C",
    },
    {
        "text": "Whats a synonym for mad?",
        "choices": ["Happy", "Angry", "Sad", "Surprise"],
        "answer": "B",
    },
    {
        "text": "What color is the ocean?",
        "choices": ["Red", "Black", "Blue", "Internet"],
        "answer": "C",
    },
    {
        "text": "How many yards is a roughing the passer flag in the NFL?",
        "choices": ["20", "25", "53", "15"],
        "answer": "D",
    },
]

players = []
players_lock = threading.Lock()
game_started = False


def accept_clients(server_sock: socket.socket):
    global game_started
    print(f"Server listening on {HOST}:{PORT}")
    while True:
        with players_lock:
            if game_started:
                break
        try:
            conn, addr = server_sock.accept()
        except OSError:
            break
        threading.Thread(
            target=handle_new_client,
            args=(conn, addr),
            daemon=True,
        ).start()


def handle_new_client(conn: socket.socket, addr):
    global players
    try:
        in_f = conn.makefile("r", encoding="utf-8", newline="\n")
        out_f = conn.makefile("w", encoding="utf-8", newline="\n")

        out_f.write("Welcome to the Networked Quiz Game!\n")
        out_f.write("Please enter your player name:\n")
        out_f.flush()

        name = in_f.readline()
        if not name:
            conn.close()
            return
        name = name.strip()
    except OSError:
        return

    player = Player(name, conn, addr)
    try:
        in_f.close()
        out_f.close()
    except OSError:
        pass

    with players_lock:
        players.append(player)

    print(f"Player '{player.name}' joined from {addr}")
    player.send_line(f"Hi {player.name}, you have joined the game lobby.")
    player.send_line("Please wait for the host to start the game...")


def broadcast_line(text: str):
    with players_lock:
        for p in players:
            if p.active:
                p.send_line(text)


def broadcast_block(lines):
    with players_lock:
        for p in players:
            if p.active:
                for line in lines:
                    p.send_line(line)


def run_game():
    with players_lock:
        active_players = [p for p in players if p.active]

    if len(active_players) < 1:
        print("No players connected. Ending game.")
        return

    broadcast_line("GAME_START")
    broadcast_line(f"Starting quiz with {len(active_players)} players!")
    broadcast_line("Answer by typing A, B, C, or D and pressing Enter.")

    total_questions = len(QUESTION_BANK)

    for q_index, q in enumerate(QUESTION_BANK):
        question_number = q_index + 1
        print(f"--- Question {question_number}/{total_questions} ---")

        block = [
            "QUESTION",
            f"Question {question_number}/{total_questions}: {q['text']}",
            f"A) {q['choices'][0]}",
            f"B) {q['choices'][1]}",
            f"C) {q['choices'][2]}",
            f"D) {q['choices'][3]}",
            "ENDQUESTION",
        ]
        broadcast_block(block)

        answers = {}
        with players_lock:
            current_players = [p for p in players if p.active]

        for p in current_players:
            try:
                p.send_line("Please enter your answer (A/B/C/D):")
                line = p.in_f.readline()
            except OSError:
                p.active = False
                continue

            if not line:
                print(f"{p.name} disconnected while answering.")
                p.active = False
                continue

            parts = line.strip().split()
            if len(parts) == 2 and parts[0].upper() == "ANSWER":
                choice = parts[1].upper()
            else:
                choice = parts[0].upper()

            if choice in ("A", "B", "C", "D"):
                answers[p] = choice
            else:
                answers[p] = None

        correct_letter = q["answer"].upper()
        correct_index = ord(correct_letter) - ord("A")
        correct_text = q["choices"][correct_index]

        summary_lines = [
            "ROUND_SUMMARY",
            f"Correct answer: {correct_letter}) {correct_text}",
        ]

        with players_lock:
            for p in players:
                if not p.active:
                    continue
                chosen = answers.get(p)
                if chosen == correct_letter:
                    p.score += 1
                    result = f"{p.name}: RIGHT (+1). Total score = {p.score}"
                elif chosen is None:
                    result = f"{p.name}: NO VALID ANSWER. Total score = {p.score}"
                else:
                    result = (
                        f"{p.name}: WRONG (you chose {chosen}). "
                        f"Total score = {p.score}"
                    )
                summary_lines.append(result)

        summary_lines.append("ENDROUND")
        broadcast_block(summary_lines)

    with players_lock:
        final_players = [p for p in players if p.active]

    final_players.sort(key=lambda p: p.score, reverse=True)

    game_over_lines = ["GAME_OVER", "Final scores:"]
    rank = 1
    for p in final_players:
        game_over_lines.append(f"{rank}. {p.name} - {p.score} points")
        rank += 1

    if final_players:
        game_over_lines.append(f"Winner: {final_players[0].name}!")
    else:
        game_over_lines.append("No winners (no active players).")

    game_over_lines.append("ENDGAME")
    broadcast_block(game_over_lines)

    with players_lock:
        for p in players:
            p.send_line("Thanks for playing. The server will now close your connection.")
            p.close()


def main():
    global game_started

    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_sock.bind((HOST, PORT))
    server_sock.listen()

    print("=== Networked Quiz Game Server ===")
    print("Waiting for players to join...")
    print(f"Clients should connect to {HOST}:{PORT}")

    accept_thread = threading.Thread(
        target=accept_clients,
        args=(server_sock,),
        daemon=True,
    )
    accept_thread.start()

    input("Press Enter to start the game (after all players have joined)...\n")

    with players_lock:
        game_started = True

    server_sock.close()
    accept_thread.join(timeout=1.0)

    print("Starting the quiz...")
    run_game()
    print("Game finished. Server shutting down.")


if __name__ == "__main__":
    main()