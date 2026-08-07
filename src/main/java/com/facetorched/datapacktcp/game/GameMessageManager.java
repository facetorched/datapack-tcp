package com.facetorched.datapacktcp.game;

import com.facetorched.datapacktcp.DatapackTcpMod;
import com.facetorched.datapacktcp.network.TcpServer;
import com.google.gson.JsonObject;

import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;

public class GameMessageManager {
	public static void broadcast(MinecraftServer server, Component message, boolean overlay, long currentTick,
			TcpServer tcpServer) {
		if (tcpServer == null)
			return;
		DatapackTcpMod.LOGGER.info("Broadcasting game message at tick " + currentTick);

		JsonObject root = new JsonObject();
		root.addProperty("type", "game_message");
		root.addProperty("tick", currentTick);
		root.addProperty("overlay", overlay);
		root.addProperty("message", message.getString());

		tcpServer.broadcast(root.toString());
	}
}
