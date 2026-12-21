import 'package:flutter/material.dart';

import 'api.dart';
import 'exam_take.dart';

/// Danh sách đề đã xuất bản.
class ExamListScreen extends StatefulWidget {
  const ExamListScreen({super.key});

  @override
  State<ExamListScreen> createState() => _ExamListScreenState();
}

class _ExamListScreenState extends State<ExamListScreen> {
  late Future<List<Map<String, dynamic>>> _exams;

  @override
  void initState() {
    super.initState();
    _exams = Api.listExams();
  }

  Future<void> _reload() async {
    setState(() => _exams = Api.listExams());
    await _exams;
  }

  Future<void> _start(Map<String, dynamic> exam) async {
    try {
      final attempt = await Api.startAttempt(exam['id'] as String);
      if (!mounted) return;
      Navigator.of(context).push(MaterialPageRoute(
        builder: (_) => ExamTakeScreen(
          attemptId: attempt['attempt_id'] as String,
          title: exam['title'] as String,
        ),
      ));
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: _reload,
      child: FutureBuilder<List<Map<String, dynamic>>>(
        future: _exams,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return ListView(children: [
              Padding(
                padding: const EdgeInsets.all(24),
                child: Text('Không tải được đề: ${snapshot.error}'),
              ),
            ]);
          }
          final exams = snapshot.data ?? [];
          if (exams.isEmpty) {
            return ListView(children: const [
              Padding(
                padding: EdgeInsets.all(24),
                child: Text('Chưa có đề nào được xuất bản.'),
              ),
            ]);
          }
          return ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: exams.length,
            separatorBuilder: (_, __) => const SizedBox(height: 12),
            itemBuilder: (context, i) {
              final exam = exams[i];
              return Card(
                child: ListTile(
                  contentPadding: const EdgeInsets.all(16),
                  title: Text(
                    exam['title'] as String,
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  subtitle: Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(
                      '${exam['duration_minutes']} phút • ${exam['question_count']} câu',
                    ),
                  ),
                  trailing: FilledButton(
                    onPressed: () => _start(exam),
                    child: const Text('Làm bài'),
                  ),
                ),
              );
            },
          );
        },
      ),
    );
  }
}
