package com.facetorched.datapacktcp.game;

import com.facetorched.datapacktcp.DatapackTcpMod;
import com.facetorched.datapacktcp.network.TcpServer;
import com.google.gson.JsonObject;

import net.minecraft.network.chat.PlayerChatMessage;
import net.minecraft.server.level.ServerPlayer;

public class ChatMessageManager {
	public static void broadcast(PlayerChatMessage message, ServerPlayer sender, long currentTick,
			TcpServer tcpServer) {
		if (tcpServer == null)
			return;
		DatapackTcpMod.LOGGER.info("Broadcasting chat message at tick " + currentTick);

		JsonObject root = new JsonObject();
		root.addProperty("type", "chat_message");
		root.addProperty("tick", currentTick);
		root.addProperty("sender", sender.getName().getString());
		root.addProperty("message", message.signedContent());

		tcpServer.broadcast(root.toString());
	}
}
