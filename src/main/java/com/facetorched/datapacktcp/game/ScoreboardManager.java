package com.facetorched.datapacktcp.game;

import java.util.HashMap;
import java.util.Map;

import com.google.gson.JsonObject;

import net.minecraft.server.MinecraftServer;
import net.minecraft.server.ServerScoreboard;
import net.minecraft.world.scores.Objective;
import net.minecraft.world.scores.PlayerScoreEntry;

public class ScoreboardManager {

	private static final Map<String, Integer> scoreCache = new HashMap<>();

	public static String poll(MinecraftServer server, long currentTick, boolean changesOnly) {
		ServerScoreboard scoreboard = server.getScoreboard();

		JsonObject scores = new JsonObject();

		for (Objective objective : scoreboard.getObjectives()) {
			JsonObject objectiveScores = new JsonObject();
			String objName = objective.getName();

			for (PlayerScoreEntry entry : scoreboard.listPlayerScores(objective)) {
				String owner = entry.owner();
				int currentValue = entry.value();

				// unique key, for example "deaths:FaceTorched"
				String cacheKey = objName + ":" + owner;

				if (!changesOnly || !scoreCache.containsKey(cacheKey) || scoreCache.get(cacheKey) != currentValue) {
					scoreCache.put(cacheKey, currentValue);
					objectiveScores.addProperty(owner, currentValue);
				}
			}
			if (objectiveScores.size() > 0) {
				scores.add(objName, objectiveScores);
			}
		}

		if (scores.size() > 0) {
			JsonObject root = new JsonObject();
			root.addProperty("type", changesOnly ? "scoreboard_change" : "scoreboard");
			root.addProperty("tick", currentTick);
			root.add("scoreboard", scores);
			return root.toString();
		}
		return null;
	}
}