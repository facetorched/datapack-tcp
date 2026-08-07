package com.facetorched.datapacktcp;

import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;
import java.io.IOException;
import java.io.Reader;
import java.io.Writer;
import java.nio.file.Path;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

import net.fabricmc.loader.api.FabricLoader;

public class ModConfig {
	private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

    // Defaults
    public int port = Constants.DEFAULT_PORT;
    public String host = Constants.LOCAL_HOST;
    public boolean streamScoreboard = true;
    public boolean scoreboardChanges = true;
    public boolean streamChatMessages = true;
    public boolean streamCommandMessages = true;
    public boolean streamGameMessages = true;
    public boolean acceptCommands = true;
	public boolean returnCommandResults = true;

    private static final String FILE_NAME = Constants.MOD_ID + ".json";

    public static ModConfig loadOrCreate() {
        Path cfgDir = FabricLoader.getInstance().getConfigDir();
        File cfgFile = cfgDir.resolve(FILE_NAME).toFile();

        ModConfig cfg = new ModConfig(); // start with defaults

        try {
            if (cfgFile.exists()) {
                try (Reader r = new FileReader(cfgFile)) {
                    JsonObject json = JsonParser.parseReader(r).getAsJsonObject();
                    merge(json, cfg); // updates from file
                }
            }
        } catch (Exception e) {
            DatapackTcpMod.LOGGER.error("Failed to read config file. Using default values instead: " + e);
        }
        cfg.save(cfgFile);
        return cfg;
    }

    private static void merge(JsonObject json, ModConfig cfg) {
        if (json.has("port")) {
            cfg.port = Math.max(1, Math.min(65535, json.get("port").getAsInt()));
        }
        if (json.has("host")) {
			cfg.host = json.get("host").getAsString();
		}
        if (json.has("streamScoreboard")) {
			cfg.streamScoreboard = json.get("streamScoreboard").getAsBoolean();
		}
		if (json.has("streamScoreboardChanges")) {
			cfg.scoreboardChanges = json.get("scoreboardChanges").getAsBoolean();
		}
		if (json.has("streamChatMessages")) {
			cfg.streamChatMessages = json.get("streamChatMessages").getAsBoolean();
		}
		if (json.has("streamCommandMessages")) {
			cfg.streamCommandMessages = json.get("streamCommandMessages").getAsBoolean();
		}
    }
    
    private void save(File file) {
        try (Writer w = new FileWriter(file)) {
            GSON.toJson(this, w);
        } catch (IOException e) {
            DatapackTcpMod.LOGGER.error("Failed to write config file: " + e);
        }
    }
}

