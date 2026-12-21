import 'package:flutter/material.dart';

import 'api.dart';

/// Kết quả: số câu đúng, sai, bỏ trống, và xem đáp án.
class ResultScreen extends StatefulWidget {
  final String attemptId;
  final String title;

  const ResultScreen({super.key, required this.attemptId, required this.title});

  @override
  State<ResultScreen> createState() => _ResultScreenState();
}

class _ResultScreenState extends State<ResultScreen> {
  Map<String, dynamic>? _attempt;
  String? _error;
  bool _showReview = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await Api.getAttempt(widget.attemptId);
      if (mounted) setState(() => _attempt = data);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title, style: const TextStyle(fontSize: 16)),
        automaticallyImplyLeading: false,
        actions: [
          IconButton(
            tooltip: 'Về trang chủ',
            icon: const Icon(Icons.home_outlined),
            onPressed: () => Navigator.of(context).popUntil((r) => r.isFirst),
          ),
        ],
      ),
      body: _error != null
          ? Center(child: Text(_error!))
          : _attempt == null
              ? const Center(child: CircularProgressIndicator())
              : _showReview
                  ? _buildReview()
                  : _buildSummary(),
    );
  }

  Widget _buildSummary() {
    final questions = (_attempt!['questions'] as List).cast<Map<String, dynamic>>();
    var correct = 0;
    var wrong = 0;
    var skipped = 0;
    for (final q in questions) {
      final choice = q['choice'] as String?;
      if (choice == null) {
        skipped++;
      } else if (choice == q['correct']) {
        correct++;
      } else {
        wrong++;
      }
    }
    final score = _attempt!['score'];

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Card(
          color: Colors.blue.shade700,
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              children: [
                const Text('Điểm của bạn', style: TextStyle(color: Colors.white70)),
                const SizedBox(height: 8),
                Text(
                  score == null ? '—' : '$score / ${questions.length}',
                  style: const TextStyle(color: Colors.white, fontSize: 36, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 4),
                Text(
                  'Đúng $correct / ${questions.length} câu',
                  style: const TextStyle(color: Colors.white70),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 16),
        Row(
          children: [
            _stat('Đúng', correct, Colors.green),
            const SizedBox(width: 8),
            _stat('Sai', wrong, Colors.red),
            const SizedBox(width: 8),
            _stat('Bỏ trống', skipped, Colors.grey),
          ],
        ),
        const SizedBox(height: 24),
        FilledButton(
          onPressed: () => setState(() => _showReview = true),
          child: const Padding(
            padding: EdgeInsets.symmetric(vertical: 12),
            child: Text('Xem đáp án'),
          ),
        ),
      ],
    );
  }

  Widget _stat(String label, int value, Color color) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 14),
        decoration: BoxDecoration(
          color: color.withValues(alpha: 0.12),
          borderRadius: BorderRadius.circular(12),
        ),
        child: Column(
          children: [
            Text('$value', style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold, color: color)),
            Text(label, style: const TextStyle(fontSize: 12)),
          ],
        ),
      ),
    );
  }

  Widget _buildReview() {
    final questions = (_attempt!['questions'] as List).cast<Map<String, dynamic>>();
    return Column(
      children: [
        Expanded(
          child: ListView.separated(
            padding: const EdgeInsets.all(16),
            itemCount: questions.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (context, i) {
              final q = questions[i];
              final choice = q['choice'] as String?;
              final correct = q['correct'] as String?;
              final options = (q['options'] as List).cast<Map<String, dynamic>>();
              String labelOf(String? key) {
                for (final o in options) {
                  if (o['key'] == key) return o['label'] as String;
                }
                return '-';
              }

              final status = choice == null
                  ? 'Bỏ trống'
                  : (choice == correct ? 'Đúng' : 'Sai');
              final color = choice == null
                  ? Colors.grey
                  : (choice == correct ? Colors.green : Colors.red);

              return Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              'Câu ${q['number'] ?? q['position']}: ${q['stem']}',
                              style: const TextStyle(fontWeight: FontWeight.w600),
                            ),
                          ),
                          Text(status, style: TextStyle(color: color, fontWeight: FontWeight.bold)),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text('Bạn chọn: ${labelOf(choice)}   •   Đáp án đúng: ${labelOf(correct)}'),
                      if ((q['hint'] as String?)?.isNotEmpty ?? false) ...[
                        const SizedBox(height: 6),
                        Text('Gợi ý: ${q['hint']}', style: const TextStyle(color: Colors.black54)),
                      ],
                    ],
                  ),
                ),
              );
            },
          ),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: OutlinedButton(
              onPressed: () => setState(() => _showReview = false),
              child: const Text('Quay lại tổng kết'),
            ),
          ),
        ),
      ],
    );
  }
}
