import socket

HOST = "127.0.0.1"
PORT = 50007


def main():
    print("=== Networked Quiz Game Client ===")
    name = input("Enter your player name: ").strip()
    if not name:
        print("You must provide a name to play.")
        return

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((HOST, PORT))
        in_f = sock.makefile("r", encoding="utf-8", newline="\n")
        out_f = sock.makefile("w", encoding="utf-8", newline="\n")

        while True:
            line = in_f.readline()
            if not line:
                print("Disconnected before game start.")
                return
            text = line.strip()
            print(text)
            if "player name" in text.lower():
                out_f.write(name + "\n")
                out_f.flush()
                break

        while True:
            line = in_f.readline()
            if not line:
                print("Server closed the connection.")
                break

            text = line.strip()

            if text == "GAME_START":
                print("\n--- Game is starting! ---")
                continue

            if text == "QUESTION":
                question_lines = []
                while True:
                    q_line = in_f.readline()
                    if not q_line:
                        print("Connection lost during question.")
                        return
                    q_text = q_line.strip()
                    if q_text == "ENDQUESTION":
                        break
                    question_lines.append(q_text)

                print()
                for ql in question_lines:
                    print(ql)

                while True:
                    answer = input(
                        "Your answer (A/B/C/D, or Q to quit): "
                    ).strip().upper()

                    if answer == "Q":
                        out_f.write("ANSWER Q\n")
                        out_f.flush()
                        print("You chose to quit. Waiting for server to close connection...")
                        break

                    if answer in ("A", "B", "C", "D"):
                        out_f.write(f"ANSWER {answer}\n")
                        out_f.flush()
                        break

                    print("Please enter A, B, C, D, or Q.")
                continue

            if text == "ROUND_SUMMARY":
                print("\n--- Round summary ---")
                while True:
                    s_line = in_f.readline()
                    if not s_line:
                        print("Connection lost during summary.")
                        return
                    s_text = s_line.strip()
                    if s_text == "ENDROUND":
                        break
                    print(s_text)
                print()
                continue

            if text == "GAME_OVER":
                print("\n=== Game over! ===")
                print("Final results:")
                while True:
                    g_line = in_f.readline()
                    if not g_line:
                        break
                    g_text = g_line.strip()
                    if g_text == "ENDGAME":
                        break
                    print(g_text)
                print("\nThank you for playing!")
                break
            print(text)


if __name__ == "__main__":
    main()