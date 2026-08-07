package com.facetorched.datapacktcp;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import com.facetorched.datapacktcp.game.ChatMessageManager;
import com.facetorched.datapacktcp.game.CommandMessageManager;
import com.facetorched.datapacktcp.game.CommandQueue;
import com.facetorched.datapacktcp.game.GameMessageManager;
import com.facetorched.datapacktcp.game.ScoreboardManager;
import com.facetorched.datapacktcp.network.TcpServer;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.message.v1.ServerMessageEvents;
import net.minecraft.resources.Identifier;
import net.minecraft.server.MinecraftServer;

public class DatapackTcpMod implements ModInitializer {

	public static ModConfig CONFIG;
	public static final Logger LOGGER = LoggerFactory.getLogger(Constants.MOD_ID);
	private TcpServer tcpServer;
	private long currentTick = 0; // relative to the server start, not world time

	@SuppressWarnings("unused")
	@Override
	public void onInitialize() {
		CONFIG = ModConfig.loadOrCreate();

		ServerLifecycleEvents.SERVER_STARTED.register((MinecraftServer server) -> {
			CommandQueue.clear(); // just to be safe i guess.
			currentTick = 0;
			tcpServer = new TcpServer(CONFIG.port, CONFIG.host);
			new Thread(tcpServer, "DatapackTCP-Server").start();
		});
		ServerLifecycleEvents.SERVER_STOPPING.register((MinecraftServer server) -> {
			CommandQueue.clear();
			if (tcpServer != null) {
				tcpServer.stop();
			}
		});
		ServerTickEvents.START_SERVER_TICK.register((MinecraftServer server) -> {
			currentTick++;
			CommandQueue.executePending(server, currentTick);
		});
		ServerTickEvents.END_SERVER_TICK.register((MinecraftServer server) -> {
			if (tcpServer != null) {
				if (CONFIG.streamScoreboard) {
					tcpServer.broadcast(ScoreboardManager.poll(server, currentTick, CONFIG.scoreboardChanges));
					if (tcpServer.hasNewClients()) { // send full scoreboard to new clients
						tcpServer.syncNewClients(ScoreboardManager.poll(server, currentTick, false));
					}
				}
			}
		});
		ServerMessageEvents.CHAT_MESSAGE.register((message, sender, params) -> {
			if (tcpServer != null && CONFIG.streamChatMessages) {
				ChatMessageManager.broadcast(message, sender, currentTick, tcpServer);
			}
		});
		ServerMessageEvents.COMMAND_MESSAGE.register((message, source, params) -> {
			if (tcpServer != null && CONFIG.streamCommandMessages) {
				CommandMessageManager.broadcast(message, source, currentTick, tcpServer);
			}
		});
		ServerMessageEvents.GAME_MESSAGE.register((server, message, overlay) -> {
			if (tcpServer != null && CONFIG.streamGameMessages) {
				GameMessageManager.broadcast(server, message, overlay, currentTick, tcpServer);
			}
		});
	}

	public static Identifier id(String path) {
		return Identifier.fromNamespaceAndPath(Constants.MOD_ID, path);
	}
}
