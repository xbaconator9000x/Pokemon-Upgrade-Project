package au.xbaconator.upgrade;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Hands the page's files to the web view, from this phone only. What changes something (net/...) needs the key that only the page gets. Plain Java, no Android. */
final class Server {
    interface Phone {
        /** One of the page's files, or null. */
        InputStream file(String path) throws IOException;
        /** Stores a finished file where the player finds it; returns where. */
        String keep(String name, InputStream in, long size) throws IOException;
        void working(boolean on);
        void progress(int part);
    }

    private static final int[] PORTS = {38417, 38423, 38431, 0};       // the same one each time: what the page remembers belongs to its address
    private final Phone phone;
    private final String key;
    private final ServerSocket socket;
    private final ExecutorService threads = Executors.newCachedThreadPool();

    Server(Phone phone, String key) throws IOException {
        this.phone = phone;
        this.key = key;
        ServerSocket s = null;
        IOException last = null;
        for (int port : PORTS) {
            try {
                s = new ServerSocket(port, 64, InetAddress.getByName("127.0.0.1"));
                break;
            } catch (IOException e) {
                last = e;
            }
        }
        if (s == null) throw last;
        socket = s;
        threads.execute(() -> {
            while (!socket.isClosed()) {
                try {
                    Socket c = socket.accept();
                    threads.execute(() -> talk(c));
                } catch (IOException e) {
                    return;
                }
            }
        });
    }

    String address() {
        return "http://127.0.0.1:" + socket.getLocalPort() + "/#app=" + key;
    }

    void stop() {
        try {
            socket.close();
        } catch (IOException ignored) {
            // it is closed either way
        }
        threads.shutdownNow();
    }

    private void talk(Socket c) {
        try (Socket s = c; InputStream in = new BufferedInputStream(s.getInputStream(), 1 << 16); OutputStream out = new BufferedOutputStream(s.getOutputStream(), 1 << 16)) {
            s.setTcpNoDelay(true);
            s.setSoTimeout(60000);
            while (answer(in, out)) out.flush();
            out.flush();
        } catch (IOException ignored) {
            // the page went away
        }
    }

    private static String line(InputStream in) throws IOException {
        StringBuilder b = new StringBuilder();
        for (int c; (c = in.read()) >= 0; ) {
            if (c == '\n') return b.toString().trim();
            if (b.length() > 8192) throw new IOException("line too long");
            b.append((char) c);
        }
        return null;
    }

    private boolean answer(InputStream in, OutputStream out) throws IOException {
        String first = line(in);
        if (first == null || first.isEmpty()) return false;
        String[] ask = first.split(" ");
        if (ask.length < 2) return false;
        Map<String, String> head = new HashMap<>();
        for (String l; (l = line(in)) != null && !l.isEmpty(); ) {
            int i = l.indexOf(':');
            if (i > 0) head.put(l.substring(0, i).trim().toLowerCase(java.util.Locale.ROOT), l.substring(i + 1).trim());
        }
        long size = head.containsKey("content-length") ? Long.parseLong(head.get("content-length")) : 0;
        String host = head.get("host");
        if (host == null || !host.startsWith("127.0.0.1:")) {
            text(out, 403, "no");
            return false;
        }
        int q = ask[1].indexOf('?');
        String path = URLDecoder.decode(q < 0 ? ask[1] : ask[1].substring(0, q), "UTF-8").substring(1);
        Map<String, String> with = new HashMap<>();
        if (q >= 0) {
            for (String p : ask[1].substring(q + 1).split("&")) {
                int e = p.indexOf('=');
                if (e > 0) with.put(p.substring(0, e), URLDecoder.decode(p.substring(e + 1), "UTF-8"));
            }
        }
        if (path.startsWith("net/")) return own(path.substring(4), with, in, size, out);
        InputStream f = path.contains("..") ? null : phone.file(path.isEmpty() ? "index.html" : path);
        if (f == null) {
            text(out, 404, "not here");
            return true;
        }
        try (InputStream g = f) {
            header(out, 200, type(path.isEmpty() ? "index.html" : path), -1, "Cache-Control: no-cache\r\n");
            chunks(g, out);
        }
        return true;
    }

    private boolean own(String what, Map<String, String> with, InputStream in, long size, OutputStream out) throws IOException {
        if (what.equals("engine.zip")) {                               // the same public file for everyone
            HttpURLConnection c = null;
            try {
                String url;
                try (InputStream u = phone.file("engine-url.txt")) {
                    url = line(u);
                }
                c = (HttpURLConnection) new URL(url).openConnection();
                c.setConnectTimeout(20000);
                c.setReadTimeout(60000);
                if (c.getResponseCode() != 200) throw new IOException("answer " + c.getResponseCode());
                try (InputStream got = c.getInputStream()) {
                    header(out, 200, "application/zip", -1, "");
                    chunks(got, out);
                }
                return true;
            } catch (IOException e) {
                text(out, 502, String.valueOf(e.getMessage()));
                return false;
            } finally {
                if (c != null) c.disconnect();
            }
        }
        if (!key.equals(with.get("key"))) {
            text(out, 403, "no");
            return false;
        }
        if (what.equals("keep") && with.containsKey("name")) {
            InputStream body = new Part(in, size);
            try {
                text(out, 200, phone.keep(with.get("name").replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", "_"), body, size));
                return true;
            } catch (IOException e) {
                while (body.read(new byte[1 << 16]) > 0) { /* the page hears the answer only after it has sent everything */ }
                text(out, 500, String.valueOf(e.getMessage()));
                return false;
            }
        }
        if (what.equals("working")) phone.working("1".equals(with.get("on")));
        else if (what.equals("progress")) phone.progress(Integer.parseInt(with.getOrDefault("part", "0")));
        else {
            text(out, 404, "not here");
            return true;
        }
        text(out, 200, "ok");
        return true;
    }

    /** The first n bytes of a stream. */
    private static final class Part extends InputStream {
        private final InputStream in;
        private long left;

        Part(InputStream in, long left) {
            this.in = in;
            this.left = left;
        }

        @Override public int read() throws IOException {
            if (left <= 0) return -1;
            left--;
            return in.read();
        }

        @Override public int read(byte[] b, int at, int n) throws IOException {
            if (left <= 0) return -1;
            int got = in.read(b, at, (int) Math.min(n, left));
            if (got > 0) left -= got;
            return got;
        }
    }

    private static void header(OutputStream out, int code, String type, long size, String more) throws IOException {
        out.write(("HTTP/1.1 " + code + " .\r\nContent-Type: " + type + "\r\nX-Content-Type-Options: nosniff\r\n" + more
                + (size >= 0 ? "Content-Length: " + size : "Transfer-Encoding: chunked") + "\r\n\r\n").getBytes(StandardCharsets.UTF_8));
    }

    private static void text(OutputStream out, int code, String text) throws IOException {
        byte[] b = text.getBytes(StandardCharsets.UTF_8);
        header(out, code, "text/plain; charset=utf-8", b.length, "");
        out.write(b);
    }

    private static void chunks(InputStream in, OutputStream out) throws IOException {
        byte[] b = new byte[1 << 16];
        for (int n; (n = in.read(b)) >= 0; ) {
            if (n == 0) continue;
            out.write((Integer.toHexString(n) + "\r\n").getBytes(StandardCharsets.US_ASCII));
            out.write(b, 0, n);
            out.write("\r\n".getBytes(StandardCharsets.US_ASCII));
        }
        out.write("0\r\n\r\n".getBytes(StandardCharsets.US_ASCII));
    }

    private static String type(String path) {
        String e = path.substring(path.lastIndexOf('.') + 1);
        switch (e) {
            case "html": return "text/html; charset=utf-8";
            case "js": case "mjs": return "text/javascript; charset=utf-8";
            case "css": return "text/css; charset=utf-8";
            case "json": case "webmanifest": return "application/json";
            case "wasm": return "application/wasm";
            case "png": return "image/png";
            case "woff2": return "font/woff2";
            default: return "application/octet-stream";
        }
    }
}
