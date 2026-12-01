package com.infinitestack.demopod.controller;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * GET <base path>/_is/metrics (POD_CONTRACT.md, section 14): the memory and CPU of this process,
 * read from /proc, in the fields the IS launcher of Python, Node and PHP apps answers. On an app
 * host the runner reads it when the cluster has no metrics-server; without it the app works and
 * its consumption is simply not shown. "_is/" belongs to the host: the IS proxy refuses it from the
 * browser, and in a cluster only the runner reaches the pod. Works on the JVM and in a GraalVM
 * native image alike.
 */
@RestController
public class IsMetricsController {

    private static final double CLOCK_TICKS = 100.0;
    private static final Pattern FIELD = Pattern.compile("^(\\w+):\\s+(\\d+)", Pattern.MULTILINE);

    private final long startedAt = System.currentTimeMillis();
    private long windowAt = startedAt;
    private double windowCpu = 0;

    @GetMapping("${infinitestack.plugin.base-path}/_is/metrics")
    public synchronized Map<String, Object> metrics() throws IOException {
        Map<String, Long> status = new LinkedHashMap<>();
        Matcher m = FIELD.matcher(Files.readString(Path.of("/proc/self/status")));
        while (m.find()) {
            status.put(m.group(1), Long.parseLong(m.group(2)));
        }
        String stat = Files.readString(Path.of("/proc/self/stat"));
        String[] fields = stat.substring(stat.lastIndexOf(')') + 2).split(" ");
        double cpuSeconds = (Long.parseLong(fields[11]) + Long.parseLong(fields[12])) / CLOCK_TICKS;

        long now = System.currentTimeMillis();
        Double millicores = now > windowAt
                ? Math.round((cpuSeconds - windowCpu) / ((now - windowAt) / 1000.0) * 10000) / 10.0 : null;
        windowAt = now;
        windowCpu = cpuSeconds;

        String cap = System.getenv("IS_APP_MAX_MEMORY_MB");
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("rss_mb", mb(status.get("VmRSS")));
        body.put("peak_rss_mb", mb(status.get("VmHWM")));
        body.put("cpu_millicores", millicores);
        body.put("cpu_seconds", Math.round(cpuSeconds * 100) / 100.0);
        body.put("threads", status.get("Threads"));
        body.put("uptime_seconds", (now - startedAt) / 1000);
        body.put("max_rss_mb", cap == null || cap.isBlank() ? 0 : Integer.parseInt(cap.trim()));
        body.put("pid", ProcessHandle.current().pid());
        return body;
    }

    private static Double mb(Long kb) {
        return kb == null ? null : Math.round(kb / 1024.0 * 10) / 10.0;
    }
}
