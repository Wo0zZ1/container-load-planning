import java.sql.Connection;
import java.sql.SQLException;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

final class PlanStore {
    record SavedPlacement(String platformNumber, int slotNo, String containerNumber) {}
    record SavedPlan(String trainNumber, String createdAt, List<SavedPlacement> placements) {}

    private final Connection connection;

    PlanStore(Connection connection) {
        this.connection = connection;
    }

    String insert(LoadPlan plan) throws SQLException {
        String id = UUID.randomUUID().toString();
        try (var statement = connection.prepareStatement(
                "INSERT INTO load_plan (id, train_number, created_at) VALUES (?, ?, ?)")) {
            statement.setString(1, id);
            statement.setString(2, plan.train().number());
            statement.setString(3, plan.createdAt().format(DateTimeFormatter.ofPattern("uuuu-MM-dd'T'HH:mm")));
            statement.executeUpdate();
        }
        try (var statement = connection.prepareStatement("""
                INSERT INTO placement (plan_id, container_number, platform_number, slot_no)
                VALUES (?, ?, ?, ?)
                """)) {
            for (Placement placement : plan.placements()) {
                statement.setString(1, id);
                statement.setString(2, placement.container().number());
                statement.setString(3, placement.platform().number());
                statement.setInt(4, placement.slotNo());
                statement.addBatch();
            }
            statement.executeBatch();
        }
        return id;
    }

    SavedPlan read(String id) throws SQLException {
        String query = """
            SELECT lp.train_number, lp.created_at, pl.platform_number, pl.slot_no, pl.container_number
            FROM load_plan lp
            LEFT JOIN placement pl ON pl.plan_id = lp.id
            LEFT JOIN train_platform tp
                ON tp.train_number = lp.train_number AND tp.platform_number = pl.platform_number
            WHERE lp.id = ?
            ORDER BY tp.order_no, pl.platform_number, pl.slot_no
            """;
        try (var statement = connection.prepareStatement(query)) {
            statement.setString(1, id);
            try (var rows = statement.executeQuery()) {
                if (!rows.next()) throw new IllegalArgumentException("Plan not found: " + id);
                String trainNumber = rows.getString("train_number");
                String createdAt = rows.getString("created_at");
                List<SavedPlacement> placements = new ArrayList<>();
                do {
                    String container = rows.getString("container_number");
                    if (container != null)
                        placements.add(new SavedPlacement(rows.getString("platform_number"),
                            rows.getInt("slot_no"), container));
                } while (rows.next());
                return new SavedPlan(trainNumber, createdAt, List.copyOf(placements));
            }
        }
    }
}
