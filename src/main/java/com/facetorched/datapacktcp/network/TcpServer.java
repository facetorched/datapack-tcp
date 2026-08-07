package com.facetorched.datapacktcp.network;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintWriter;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CopyOnWriteArrayList;

import com.facetorched.datapacktcp.Constants;
import com.facetorched.datapacktcp.DatapackTcpMod;
import com.facetorched.datapacktcp.game.CommandQueue;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;

public class TcpServer implements Runnable {
	private final int port;
	private final String host;
	private volatile boolean running = true;
	private ServerSocket serverSocket;

	// Thread-safe list of all connected client output streams
	private final List<PrintWriter> connectedClients = new CopyOnWriteArrayList<>();
	private final ConcurrentLinkedQueue<PrintWriter> newClients = new ConcurrentLinkedQueue<>();

	public TcpServer(int port, String host) {
		this.port = port;
		if (!host.equals(Constants.LOCAL_HOST)) {
			DatapackTcpMod.LOGGER.warn("Binding to a non-localhost currently has no security.");
		}
		this.host = host;
	}

	@Override
	public void run() {
		try {
			serverSocket = new ServerSocket(port, 50, InetAddress.getByName(host));
			DatapackTcpMod.LOGGER.info("Listening on " + host + ":" + port);

			while (running) {
				Socket clientSocket = serverSocket.accept();
				handleClient(clientSocket);
			}
		} catch (IOException e) {
			if (running)
				e.printStackTrace();
		}
	}

	private void handleClient(Socket socket) {
		DatapackTcpMod.LOGGER.info("Client connected: " + socket.getInetAddress());

		new Thread(() -> {
			PrintWriter out = null;
			try (BufferedReader in = new BufferedReader(new InputStreamReader(socket.getInputStream()))) {

				out = new PrintWriter(socket.getOutputStream(), true);
				newClients.add(out);
				String line;
				// Blocking this thread while listening for commands from the client.
				while ((line = in.readLine()) != null) {
					if (DatapackTcpMod.CONFIG.acceptCommands) {
						JsonObject json = JsonParser.parseString(line).getAsJsonObject();
						if (json.get("type").getAsString().equals("command")) {
							long tick = json.has("tick") ? json.get("tick").getAsLong() : 0;
							String id = json.has("id") ? json.get("id").getAsString() : null;
							CommandQueue.queue(tick, json.get("command").getAsString(), out, id);
						}
					}
				}
			} catch (Exception e) {
				DatapackTcpMod.LOGGER.error("Client disconnected.");
			} finally {
				// When the loop finishes (client disconnected), remove it from the list
				if (out != null) {
					connectedClients.remove(out);
					newClients.remove(out);
				}
				try {
					socket.close();
				} catch (IOException ignored) {
				}
				DatapackTcpMod.LOGGER.error("Client disconnected safely.");
			}
		}).start();
	}

	// This should get called from the main thread every tick.
	public void broadcast(String jsonPayload) {
		if (jsonPayload == null || jsonPayload.isEmpty())
			return;
		for (PrintWriter client : connectedClients) {
			broadcastTo(jsonPayload, client);
		}
	}

	private boolean broadcastTo(String jsonPayload, PrintWriter client) {
		client.println(jsonPayload);
		if (client.checkError()) {
			connectedClients.remove(client);
			return false;
		}
		return true;
	}

	public boolean hasNewClients() {
		return !newClients.isEmpty();
	}

	public void syncNewClients(String jsonPayload) {
		if (jsonPayload == null || jsonPayload.isEmpty())
			return;
		PrintWriter client;
		while ((client = newClients.poll()) != null) {
			if (broadcastTo(jsonPayload, client)) {
				connectedClients.add(client);
			}
		}
	}

	public void stop() {
		running = false;
		try {
			if (serverSocket != null)
				serverSocket.close();
		} catch (IOException ignored) {
		}
	}
}