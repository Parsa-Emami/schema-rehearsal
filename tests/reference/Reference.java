import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.FlywayException;

// Test-only oracle. No external connection strings or migration folders.
public final class Reference {
    static String scalar(Statement statement, String query) throws SQLException {
        try (var rs = statement.executeQuery(query)) {
            if (!rs.next()) throw new AssertionError("missing result");
            String answer = rs.getString(1);
            if (rs.next()) throw new AssertionError("multiple results");
            return answer;
        }
    }

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(args[0]);
        if (port < 1024 || port > 65535) throw new IllegalArgumentException();
        String password = Files.readString(Path.of("password")).trim();
        String url = "jdbc:postgresql://127.0.0.1:" + port + "/postgres?connectTimeout=5&socketTimeout=20";
        try (Connection connection = DriverManager.getConnection(url, "postgres", password);
             Statement sql = connection.createStatement()) {
            for (String scenario : new String[]{"pass", "finding", "rollback"}) {
                String schema = "lab_" + scenario;
                sql.execute("CREATE SCHEMA " + schema);
                sql.execute("SET search_path TO " + schema);
                sql.execute(Files.readString(Path.of("seed.sql")));
                var tool = Flyway.configure().dataSource(url, "postgres", password)
                        .schemas(schema).defaultSchema(schema).baselineOnMigrate(true).baselineVersion("0")
                        .locations("filesystem:" + Path.of(scenario).toAbsolutePath())
                        .cleanDisabled(true).load();
                boolean failed = false;
                try {
                    tool.migrate();
                } catch (FlywayException e) {
                    Throwable cause = e;
                    while (cause != null && !(cause instanceof SQLException)) cause = cause.getCause();
                    if (!(cause instanceof SQLException sq) || !"22012".equals(sq.getSQLState())) throw e;
                    failed = true;
                }
                String history = scalar(sql, "SELECT string_agg(script, ',' ORDER BY installed_rank)"
                        + " FROM flyway_schema_history WHERE success AND type='SQL'");
                String columns = scalar(sql, "SELECT string_agg(column_name, ',' ORDER BY ordinal_position)"
                        + " FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='items'");
                String indexed = scalar(sql, "SELECT count(*) FROM pg_indexes WHERE schemaname=current_schema()"
                        + " AND indexname='items_payload_idx'");
                if (!"100".equals(scalar(sql, "SELECT count(*) FROM items"))) throw new AssertionError("row loss");
                boolean oldClient = true;
                try {
                    sql.executeQuery("SELECT id, payload FROM items LIMIT 1").close();
                } catch (SQLException e) {
                    if (!"42703".equals(e.getSQLState())) throw e;
                    oldClient = false;
                }
                System.out.printf("RESULT %s %s %s %s %s %s%n", scenario, history, columns, indexed, failed, oldClient);
            }
        }
    }
}
