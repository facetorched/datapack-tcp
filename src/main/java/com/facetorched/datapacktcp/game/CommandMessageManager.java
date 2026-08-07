package com.facetorched.datapacktcp.game;

import com.facetorched.datapacktcp.DatapackTcpMod;
import com.facetorched.datapacktcp.network.TcpServer;
import com.google.gson.JsonObject;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.network.chat.PlayerChatMessage;

public class CommandMessageManager {
	public static void broadcast(PlayerChatMessage message, CommandSourceStack source, long currentTick,
			TcpServer tcpServer) {
		if (tcpServer == null)
			return;
		DatapackTcpMod.LOGGER.info("Broadcasting command message at tick " + currentTick);

		JsonObject root = new JsonObject();
		root.addProperty("type", "command_message");
		root.addProperty("tick", currentTick);
		root.addProperty("source", source.getTextName());
		root.addProperty("message", message.signedContent());

		tcpServer.broadcast(root.toString());
	}
}
