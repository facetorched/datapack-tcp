package com.facetorched.datapacktcp.game;

import java.io.PrintWriter;
import java.util.concurrent.ConcurrentLinkedQueue;

import com.facetorched.datapacktcp.DatapackTcpMod;
import com.google.gson.JsonObject;
import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.exceptions.CommandSyntaxException;

import net.minecraft.commands.CommandSourceStack;
import net.minecraft.server.MinecraftServer;

public class CommandQueue {

	private static class QueuedCommand {
		long executeAtTick;
		String command;
		PrintWriter client;
		String requestId; // Optional

		QueuedCommand(long tick, String cmd, PrintWriter client, String requestId) {
			this.executeAtTick = tick;
			this.command = cmd;
			this.client = client;
			this.requestId = requestId;
		}
	}

	// Thread-safe queue since TCP threads write to it and the Main thread reads it
	private static final ConcurrentLinkedQueue<QueuedCommand> queue = new ConcurrentLinkedQueue<>();

	public static void queue(long tick, String command, PrintWriter client, String requestId) {
		queue.add(new QueuedCommand(tick, command, client, requestId));
	}

	public static void executePending(MinecraftServer server, long currentTick) {
		// Iterate and remove commands that are ready.
		queue.removeIf(queuedCmd -> {
			if (currentTick >= queuedCmd.executeAtTick) {
				CommandDispatcher<CommandSourceStack> dispatcher = server.getCommands().getDispatcher();
				CommandSourceStack sourceStack = server.createCommandSourceStack();

				boolean returnCommandResults = DatapackTcpMod.CONFIG.returnCommandResults;

				JsonObject response = new JsonObject();
				if (returnCommandResults) {
					response.addProperty("type", "command_result");
					response.addProperty("tick", currentTick);
					response.addProperty("command", queuedCmd.command);
					if (queuedCmd.requestId != null) {
						response.addProperty("id", queuedCmd.requestId);
					}
				}

				try {
					// Execute returns an int (such as the number of entities affected)
					int result = dispatcher.execute(queuedCmd.command, sourceStack);
					if (returnCommandResults) {
						response.addProperty("success", true);
						response.addProperty("result", result);
					}
				} catch (CommandSyntaxException e) {
					DatapackTcpMod.LOGGER.error("Failed to execute command: " + queuedCmd.command, e);
					if (returnCommandResults) {
						response.addProperty("success", false);
						response.addProperty("error", e.getMessage());
					}
				}

				if (returnCommandResults && queuedCmd.client != null && !queuedCmd.client.checkError()) {
					// PrintWriter should be thread-safe for writing.
					queuedCmd.client.println(response.toString());
				}

				return true; // Remove from queue
			}
			return false; // Keep in queue
		});
	}

	public static void clear() {
		queue.clear();
	}
}