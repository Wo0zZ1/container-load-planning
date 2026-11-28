import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

final class JdbcDataset {
    private final Connection connection;

    JdbcDataset(Connection connection) {
        this.connection = connection;
    }

    Train train(String number) throws SQLException {
        String query = """
            SELECT t.departure_date, t.max_length_m, r.id AS request_id,
                   r.number AS request_number, r.approval_date,
                   o.id AS organizer_id, o.inn, o.name
            FROM train t
            JOIN request r ON r.id = t.request_id
            JOIN organizer o ON o.id = r.organizer_id
            WHERE t.number = ?
            """;
        try (var statement = connection.prepareStatement(query)) {
            statement.setString(1, number);
            try (var row = statement.executeQuery()) {
                if (!row.next()) throw new IllegalArgumentException("Train not found: " + number);
                Organizer organizer = new Organizer(row.getInt("organizer_id"),
                    row.getString("inn"), row.getString("name"));
                Request request = new Request(row.getInt("request_id"), organizer,
                    row.getString("request_number"), row.getString("approval_date"));
                return new Train(number, request, row.getString("departure_date"),
                    row.getDouble("max_length_m"), composition(number));
            }
        }
    }

    private List<TrainPlatform> composition(String number) throws SQLException {
        String query = """
            SELECT p.number, p.stops_layout, m.code, m.length_m, m.length_ft,
                   m.load_capacity, m.max_teu, tp.order_no
            FROM train_platform tp
            JOIN platform p ON p.number = tp.platform_number
            JOIN platform_model m ON m.code = p.model_code
            WHERE tp.train_number = ?
            ORDER BY tp.order_no
            """;
        List<TrainPlatform> composition = new ArrayList<>();
        try (var statement = connection.prepareStatement(query)) {
            statement.setString(1, number);
            try (var rows = statement.executeQuery()) {
                while (rows.next()) {
                    PlatformModel model = new PlatformModel(rows.getString("code"),
                        rows.getDouble("length_m"), rows.getInt("length_ft"),
                        rows.getDouble("load_capacity"), rows.getDouble("max_teu"));
                    Platform platform = new Platform(rows.getString("number"), model,
                        rows.getString("stops_layout"));
                    composition.add(new TrainPlatform(number, platform, rows.getInt("order_no")));
                }
            }
        }
        return composition;
    }

    List<Container> containersFor(Train train) throws SQLException {
        String query = """
            SELECT c.number, c.gross_mass, c.dest_station, t.code, t.length_ft, t.max_gross_mass
            FROM container c
            JOIN container_type t ON t.code = c.type_code
            WHERE c.request_id = ?
            ORDER BY c.number
            """;
        List<Container> containers = new ArrayList<>();
        try (var statement = connection.prepareStatement(query)) {
            statement.setInt(1, train.request().id());
            try (var rows = statement.executeQuery()) {
                while (rows.next()) {
                    String number = rows.getString("number");
                    String code = rows.getString("code");
                    ContainerType type = new ContainerType(code, rows.getInt("length_ft"),
                        rows.getDouble("max_gross_mass"));
                    double mass = rows.getDouble("gross_mass");
                    String destination = rows.getString("dest_station");
                    containers.add(type.lengthFt() == 40
                        ? new Container40(number, train.request(), type, code, mass, destination)
                        : new Container20(number, train.request(), type, code, mass, destination));
                }
            }
        }
        return containers;
    }
}
