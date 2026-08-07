import socket
import json
import datetime

HOST = '127.0.0.1'
PORT = 25566

def send_command(sock, command, tick=0):
    """Formats and sends a command payload to the Java mod."""
    payload = {
        "type": "command",
        "tick": tick,
        "command": command
    }
    # Remember to send the newline!
    sock.sendall((json.dumps(payload) + '\n').encode('utf-8'))

def listen_to_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        print(f"Connecting to {HOST}:{PORT}...")
        s.connect((HOST, PORT))
        print("Connected!")
        f = s.makefile('r', encoding='utf-8')

        while True:
            line = f.readline()
            if not line:
                break # Connection terminated. I'm sorry to interrupt you...
            try:
                data = json.loads(line)
                if "scoreboard" in data.get("type"): # full or change
                    scores = data.get("scoreboard", {})
                    if "magic_click" in scores:
                        for player, score_value in scores["magic_click"].items():
                            print(f"[Tick {data['tick']}] {player} magic_click is now: {score_value}")
                            now = datetime.datetime.now().strftime("%I:%M:%S %p")
                            cmd = f'tellraw {player} {{"text":"[Python] The time is {now}","color":"gold"}}'
                            send_command(s, cmd)
                            syntax_error_cmd = f'give @p minecraft:stoen' # intentional typo to demonstrate error handling
                            send_command(s, syntax_error_cmd)
                    if "constant" in scores:
                        for player, score_value in scores["constant"].items():
                            print(f"[Tick {data['tick']}] {player} stores a constant: {score_value}")
                elif data.get("type") == "chat_message":
                    print(f"[Chat Message] {data.get('sender')}: {data.get('message')}")
                elif data.get("type") == "game_message":
                    overlay_text = "(overlay) " if data.get('overlay') else ''
                    print(f"[Game Message] {overlay_text}{data.get('message')}")
                elif data.get("type") == "command_message":
                    print(f"[Command Message] {data.get('source')} executed: {data.get('message')}")
                elif data.get("type") == "command_result":
                    if data["success"]:
                        print(f"[Tick {data['tick']}] command: {data.get('command')} result: {data.get('result')}")
                    else:
                        print(f"[Tick {data['tick']}] command: {data.get('command')} error: {data.get('error')}")
            except json.JSONDecodeError:
                print("Failed to decode JSON:", line)

if __name__ == "__main__":
    listen_to_server()