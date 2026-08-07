import socket
import json
import threading
import re
import ollama

# --- Configuration ---
TCP_HOST = '127.0.0.1'
TCP_PORT = 25566
OLLAMA_MODEL = "granite4.1:8b" # Change this to your preferred model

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

chat_history = [
    {"role": "system", "content": SYSTEM_PROMPT}
]
MAX_HISTORY = 10 # How many past messages to remember

def send_to_mod(sock, command, tick=0):
    payload = {"type": "command", "tick": tick, "command": command}
    try:
        sock.sendall((json.dumps(payload) + '\n').encode('utf-8'))
    except Exception as e:
        print(f"Failed to send command: {e}")

def process_llm_request(sender, message, sock):
    print(f"\nAsking LLM to process request from {sender}...")
    
    msg = f"'{sender}' says: {message}"
    chat_history.append({"role": "user", "content": msg})
    
    # Prevent the memory from growing forever and crashing your RAM
    # Ensure system prompt is not removed
    if len(chat_history) > MAX_HISTORY + 1:
        chat_history.pop(1)
        
    try:
        # Send message to LLM
        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=chat_history,
            stream=False
        )
        
        reply_text = response['message']['content']
        
        # Add to memory
        chat_history.append({"role": "assistant", "content": reply_text})

        # Extract commands using Regex
        commands = re.findall(r'<CMD>(.*?)</CMD>', reply_text, re.IGNORECASE | re.DOTALL)
        chat_reply = re.sub(r'<CMD>.*?</CMD>', '', reply_text, flags=re.IGNORECASE | re.DOTALL).strip()

        # Execute the commands
        for cmd in commands:
            cmd = cmd.strip()
            if cmd.startswith('/'):
                cmd = cmd[1:]
            print(f"[LLM] Executing command: /{cmd}")
            send_to_mod(sock, cmd)
            
        # Write to chat
        if chat_reply:
            tellraw_json = json.dumps({"text": f"[LLM] {chat_reply}", "color": "light_purple"})
            send_to_mod(sock, f"tellraw @a {tellraw_json}")
            print(f"[LLM] Response: {chat_reply}")

    except Exception as e:
        print(f"[LLM] Error: {e}")
        error_msg = json.dumps({"text": "[LLM] Unexpected error occurred.", "color": "red"})
        send_to_mod(sock, f"tellraw @a {error_msg}")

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
                if data.get("type") == "chat_message":
                    sender = data.get("sender")
                    message = data.get("message")
                    
                    print(f"[Chat] {sender}: {message}")
                    
                    threading.Thread(target=process_llm_request, args=(sender, message, s)).start()

                if data.get("type") == "command_result":
                    if not data["success"]:
                        print(f"[Server] command: {data.get('command')} error: {data.get('error')}")
                        send_to_mod(s, f'tellraw @a {{"text":"[Server] command: {data.get("command")} error: {data.get("error")}","color":"red"}}')
                        
            except json.JSONDecodeError:
                pass

if __name__ == "__main__":
    listen_to_server()