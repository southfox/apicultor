class Apiary {
  const Apiary({required this.id, required this.name, required this.createdAt});

  final String id;
  final String name;
  final DateTime createdAt;

  factory Apiary.fromRow(Map<String, Object?> row) => Apiary(
    id: row['id']! as String,
    name: row['name']! as String,
    createdAt: DateTime.parse(row['created_at']! as String),
  );

  @override
  bool operator ==(Object other) => other is Apiary && other.id == id;

  @override
  int get hashCode => id.hashCode;
}

enum HiveCondition { i, ii, iii }

/// A hive plus what its history says about it right now.
///
/// [condition] and [queenSeen] come from the latest inspection and are null
/// for a hive that was never inspected. [pendingTasks] counts open tasks.
class Hive {
  const Hive({
    required this.id,
    required this.apiaryId,
    required this.code,
    required this.condition,
    required this.queenSeen,
    required this.pendingTasks,
  });

  final String id;
  final String apiaryId;
  final String code;
  final HiveCondition? condition;
  final bool? queenSeen;
  final int pendingTasks;

  factory Hive.fromRow(Map<String, Object?> row) {
    final condition = row['condition'] as String?;
    final queenSeen = row['queen_seen'] as int?;
    return Hive(
      id: row['id']! as String,
      apiaryId: row['apiary_id']! as String,
      code: row['code']! as String,
      condition: condition == null
          ? null
          : HiveCondition.values.byName(condition),
      queenSeen: queenSeen == null ? null : queenSeen == 1,
      pendingTasks: row['pending_tasks']! as int,
    );
  }
}

class DuplicateHiveCodeException implements Exception {
  const DuplicateHiveCodeException(this.code);
  final String code;

  @override
  String toString() => 'DuplicateHiveCodeException: $code';
}
