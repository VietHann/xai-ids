import java.lang.reflect.Method;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

/**
 * Calls the pinned CICFlowMeter 4.0 per-PCAP extraction path directly.
 * This bypasses only the CLI's Apache Tika MIME sniffing / directory filter;
 * PacketReader, FlowGenerator, feature calculation, and CSV writer remain the
 * exact classes from the hash-pinned CICFlowMeter 4.0 JAR.
 */
public final class IoMTDirectCfmRunner {
    private static final long FLOW_TIMEOUT_NANOS = 120_000_000L;
    private static final long ACTIVITY_TIMEOUT_NANOS = 5_000_000L;

    private IoMTDirectCfmRunner() {}

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("usage: IoMTDirectCfmRunner <capture.pcap> <output-dir>");
        }
        Path capture = Paths.get(args[0]).toRealPath();
        Path output = Paths.get(args[1]).toAbsolutePath();
        if (!Files.isRegularFile(capture)) {
            throw new IllegalArgumentException("Input is not a regular file: " + capture);
        }
        Files.createDirectories(output);

        Class<?> command = Class.forName("cic.cs.unb.ca.ifm.Cmd");
        Method extractor = command.getDeclaredMethod(
                "readPcapFile", String.class, String.class, long.class, long.class);
        extractor.setAccessible(true);
        System.out.println("Direct CICFlowMeter 4.0 extraction: " + capture.getFileName());
        System.out.println("Pinned method: " + extractor.toGenericString());
        extractor.invoke(null, capture.toString(), output.toString(),
                FLOW_TIMEOUT_NANOS, ACTIVITY_TIMEOUT_NANOS);
        System.out.println("Completed!");
    }
}
