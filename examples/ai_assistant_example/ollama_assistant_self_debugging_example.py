import socket
import json
import threading
import re
import ollama
import uuid

# --- Configuration ---
TCP_HOST = '127.0.0.1'
TCP_PORT = 25566
OLLAMA_MODEL = "granite4.1:8b" # Change this to your preferred model
MAX_RETRIES = 3 # How many times the LLM is allowed to try fixing its errors
MAX_HISTORY = 10 # How many past messages to remember

SYSTEM_PROMPT = """You are a helpful and god-like Minecraft Server Assistant. 
You can talk to players and execute server commands to help them.

If you want to execute commands, you MUST wrap them in <CMD> tags.
To run multiple commands, each must be wrapped in its own <CMD> tag. Keep in mind they are run in order.
Example: <CMD>weather rain</CMD><CMD>say it is raining</CMD>
Any text outside <CMD> tags goes to the game chat. Keep chat to 1 or 2 short sentences.

Import syntax rules and changes for Minecraft version 26.2:

- You MUST use lowercase (snake_case) for all command keywords, enchantments, components, IDs etc.
- Fill command: fill <from> <to> <block> [destroy|hollow|keep|outline|replace]. The replace option: fill <from> <to> <block> replace [<block_predicate>]
- Block predicate: block_id[block_states]{data_tags}. Block states and data tags are optional.
- Execute command: execute [at <targets>] [as <targets>] [on <relation>] [in <dimension>] [positioned <pos>] [rotated <rotation>] [facing <pos>|entity <target> [<anchor>]] [anchored <anchor>] [if|unless <condition>] run <command>
- For example to summon lightning at zombies around a player: /execute at @e[type=zombie,distance=..10] as Player1 run summon minecraft:lightning_bolt
- Execute command: You must use "at" to target an entity or player location other than the server spawn point.
- For example to place a block under a player's location: /execute at Player1 run setblock ~ ~-1 ~ minecraft:stone
- Summon command: summon <entity> [<pos>] [<nbt>]
- The /function command no longer has a result unless it uses /return, it will no longer return the number of commands executed.
- Attribute operations were renamed: add is now add_value, multiply_base is now add_multiplied_base, multiply is now add_multiplied_total.
- Unstructured NBT tags on items tags (tag field) has been replaced with bracketed structured components. This impacts /give, /clear, and commands using item NBT. Below are some examples:
- BAD: iron_axe{display:{Name:'[{"text":"hello","italic":false}]'},Unbreakable:1,Damage:10}. GOOD: iron_axe[custom_name=[{"text":"hello","italic":false}],unbreakable={},damage=10].
- BAD: diamond_sword{Enchantments:[{lvl:2,id:sharpness}]}. GOOD: diamond_sword[enchantments={sharpness:2}]
- For /execute if items and /clear, check component existence with [component_name] or [!component_name]. Match item count with [count=4].
- Slot Name examples: 'player.cursor' or 'player.crafting.0' or 'saddle'. Wildcards are allowed: container.*, hotbar.*, inventory.*, armor.*, weapon.*.
- Particles with extra options now use structured components (e.g., dust{color:[0.1,0.2,0.3],scale:0.4}).
- Added entity selector @n, which selects the nearest entity. It functions like e[sort=nearest,limit=1].
- The uuid and name arguments in the /attribute command have been replaced with a single id argument.
- Added the /rotate command, with syntax: rotate <target> <rotation> or rotate <target> facing <facingLocation> orrotate <target> facing entity <facingTarget> [<facingAnchor>]
- To reset an attribute: /attribute <target> <attribute> base reset.
- leash_knots, fishing_bobbers, and lightning_bolts are no longer rideable with /ride
- /setblock and /fill now preserve existing block entity data. Specify '{}' at the end to explicitly clear it.
- Strict placement: Use the 'strict' option in /fill, /clone, /setblock, and /place template to place blocks without triggering block updates.
- Target Selectors: Use '@n' to select the nearest entity. To target a specific player, use the name component (e.g., @p[name=Player1]).
- Execute Relations: '/execute on <relation>' supports owner, vehicle, passengers, controller, leasher, target, and attacker.
- Execute Checks: '/execute if|unless loaded <pos>' checks if chunks are loaded. '/execute if|unless dimension <dimension>' checks current dimension. '/execute if|unless items <source> <slots> <predicate>' checks item slots.
- The following game rules have been renamed: announceAdvancements to show_advancement_messages, commandBlocksEnabled to command_blocks_work, command_modification_block_limit to max_block_modifications, 
  disableElytraMovementCheck to elytra_movement_check (value inverted), disablePlayerMovementCheck to player_movement_check (value inverted), disableRaids to raids (value inverted), 
  doDaylightCycle to advance_time, doEntityDrops to entity_drops, doImmediateRespawn to immediate_respawn, doInsomnia to spawn_phantoms, doLimitedCrafting to limited_crafting, doMobLoot to mob_drops, 
  doMobSpawning to spawn_mobs, doPatrolSpawning to spawn_patrols, doTileDrops to block_drops, doTraderSpawning to spawn_wandering_traders, doVinesSpread to spread_vines, doWardenSpawning to spawn_wardens, 
  doWeatherCycle to advance_weather, maxCommandChainLength to max_command_sequence_length, maxCommandForkCount to max_command_forks, naturalRegeneration to natural_health_regeneration, 
  snowAccumulationHeight to max_snow_accumulation_height, spawnRadius to respawn_radius, and spawnerBlocksEnabled to spawner_blocks_work.
- Added /swing: Triggers arm swing via '/swing [<selector>] [mainhand|offhand]'.
- /time: Can now specify a world clock via '/time [of <clock>] rate <rate>'.
"""

# Concurrency locks and state
chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
history_lock = threading.Lock() # Prevents issues if multiple players type at once

# Dictionary to route command_results back to the thread that sent them
# Format: { "request_id": {"expected": int, "results": list, "event": threading.Event()} }
pending_requests = {}

def send_to_mod(sock, command, request_id=None, tick=0):
    payload = {"type": "command", "tick": tick, "command": command}
    if request_id:
        payload["id"] = request_id
        
    try:
        sock.sendall((json.dumps(payload) + '\n').encode('utf-8'))
    except Exception as e:
        print(f"Failed to send command: {e}")

def add_to_history(role, content):
    """Safely adds a message to the shared history and enforces the limit."""
    with history_lock:
        chat_history.append({"role": role, "content": content})
        if len(chat_history) > MAX_HISTORY + 1:
            chat_history.pop(1)

def process_llm_request(sender, message, sock):
    print(f"\nAsking LLM to process request from {sender}...")
    
    user_msg = f"Player '{sender}' says: {message}"
    add_to_history("user", user_msg)
    
    for attempt in range(MAX_RETRIES):
        try:
            with history_lock:
                current_history = list(chat_history) 
                
            response = ollama.chat(
                model=OLLAMA_MODEL,
                messages=current_history,
                stream=False
            )
            
            reply_text = response['message']['content']
            add_to_history("assistant", reply_text)

            # Extract commands and text
            commands = re.findall(r'<CMD>(.*?)</CMD>', reply_text, re.IGNORECASE | re.DOTALL)
            chat_reply = re.sub(r'<CMD>.*?</CMD>', '', reply_text, flags=re.IGNORECASE | re.DOTALL).strip()

            # only send the LLM's conversational response on the first attempt.
            if attempt == 0 and chat_reply:
                tellraw_json = json.dumps({"text": f"[LLM] {chat_reply}", "color": "light_purple"})
                send_to_mod(sock, f"tellraw @a {tellraw_json}")
                print(f"[LLM] Response: {chat_reply}")

            if commands:
                request_id = uuid.uuid4().hex
                event = threading.Event()
                pending_requests[request_id] = {
                    "expected": len(commands),
                    "results": [],
                    "event": event
                }

                # Send all commands
                for cmd in commands:
                    cmd = cmd.strip()
                    if cmd.startswith('/'):
                        cmd = cmd[1:]
                    print(f"[LLM] Executing command: /{cmd}")
                    send_to_mod(sock, cmd, request_id=request_id)

                # Wait for Java to execute and return all results
                event.wait(timeout=5.0) 
                
                # Check for errors
                results = pending_requests[request_id]["results"]
                errors = []
                for res in results:
                    if not res.get("success"):
                        errors.append(f"/{res.get('command')} -> {res.get('error')}")

                del pending_requests[request_id]

                if errors:
                    error_feedback = (
                        "System Alert: The following commands failed to execute due to syntax errors:\n" 
                        + "\n".join(errors) 
                        + "\n\nPlease rewrite these commands with the correct syntax."
                    )
                    add_to_history("user", error_feedback)
                    
                    if attempt < MAX_RETRIES - 1:
                        # Notify the server it's working on a fix
                        retry_msg = json.dumps({"text": f"[LLM] Oops, syntax error. Retrying (Attempt {attempt+1}/{MAX_RETRIES})...", "color": "yellow"})
                        send_to_mod(sock, f"tellraw @a {retry_msg}")
                        print(f"[LLM] Detected {len(errors)} error(s). Retrying...")
                        continue
                    else:
                        # Give up and print all errors to the user
                        formatted_errors = "\\n".join(errors)
                        fail_msg = json.dumps({"text": f"[LLM] I couldn't fix it. Errors:\n{formatted_errors}", "color": "red"})
                        send_to_mod(sock, f"tellraw @a {fail_msg}")
                        print(f"[LLM] Gave up after {MAX_RETRIES} attempts.")
                        break # Stop trying

            if attempt > 0:
                success_msg = json.dumps({"text": f"[LLM] Fixed it!", "color": "green"})
                send_to_mod(sock, f"tellraw @a {success_msg}")
            break 

        except Exception as e:
            print(f"[LLM] Error: {e}")
            error_msg = json.dumps({"text": "[LLM] I have been disconnected.", "color": "red"})
            send_to_mod(sock, f"tellraw @a {error_msg}")
            break

def listen_to_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        print(f"Connecting to Minecraft at {TCP_HOST}:{TCP_PORT}...")
        s.connect((TCP_HOST, TCP_PORT))
        print("Connected! Listening for chat messages...")
        
        f = s.makefile('r', encoding='utf-8')
        
        while True:
            line = f.readline()
            if not line:
                break 
                
            try:
                data = json.loads(line)
                msg_type = data.get("type")
                
                # Handle incoming chat messages
                if msg_type == "chat_message":
                    sender = data.get("sender")
                    message = data.get("message")
                    print(f"[Chat] {sender}: {message}")
                    threading.Thread(target=process_llm_request, args=(sender, message, s)).start()
                
                # Handle command results and route them to waiting threads
                elif msg_type == "command_result":
                    req_id = data.get("id")
                    if req_id and req_id in pending_requests:
                        tracker = pending_requests[req_id]
                        tracker["results"].append(data)
                        
                        # If we have received all expected results, resume the LLM thread
                        if len(tracker["results"]) >= tracker["expected"]:
                            tracker["event"].set()
                            
            except json.JSONDecodeError:
                pass

if __name__ == "__main__":
    listen_to_server()