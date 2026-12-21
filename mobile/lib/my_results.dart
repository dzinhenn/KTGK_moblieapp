import 'package:flutter/material.dart';

import 'api.dart';
import 'result_screen.dart';

/// Danh sách các lượt làm bài của sinh viên.
class MyResultsScreen extends StatefulWidget {
  const MyResultsScreen({super.key});

  @override
  State<MyResultsScreen> createState() => _MyResultsScreenState();
}

class _MyResultsScreenState extends State<MyResultsScreen> {
  late Future<List<Map<String, dynamic>>> _attempts;

  @override
  void initState() {
    super.initState();
    _attempts = Api.myAttempts();
  }

  Future<void> _reload() async {
    setState(() => _attempts = Api.myAttempts());
    await _attempts;
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<List<Map<String, dynamic>>>(
        future: _attempts,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(padding: const EdgeInsets.all(24), child: Text('${snapshot.error}')),
            ]);
          }
          final items = snapshot.data ?? [];
          if (items.isEmpty) {
            return ListView(children: const [
              Padding(padding: EdgeInsets.all(24), child: Text('Bạn chưa làm bài nào.')),
            ]);
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: items.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, i) {
              final a = items[i];
              final submitted = a['submitted'] as bool;
              return Card(
                child: ListTile(
                  contentPadding: const EdgeInsets.all(14),
                  title: Text(a['exam_title'] as String),
                  subtitle: Text(
                    submitted
                        ? 'Điểm: ${a['score']} • Đúng ${a['correct']} • Sai ${a['wrong']} • Bỏ trống ${a['skipped']}'
                        : 'Chưa nộp bài',
                  ),
                  trailing: submitted ? const Icon(Icons.chevron_right) : null,
                  onTap: submitted
                      ? () => Navigator.of(context).push(MaterialPageRoute(
                            builder: (_) => ResultScreen(
                              attemptId: a['attempt_id'] as String,
                              title: a['exam_title'] as String,
                            ),
                          ))
                      : null,
                ),
              );
            },
          );
        },
      ),
    );
  }
}
