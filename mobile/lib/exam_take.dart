import 'dart:async';

import 'package:flutter/material.dart';

import 'api.dart';
import 'result_screen.dart';

const _warningAt = Duration(minutes: 5);

/// Màn hình làm bài: đếm ngược, lưu đáp án, cảnh báo, tự thu bài khi hết giờ.
class ExamTakeScreen extends StatefulWidget {
  final String attemptId;
  final String title;

  const ExamTakeScreen({super.key, required this.attemptId, required this.title});

  @override
  State<ExamTakeScreen> createState() => _ExamTakeScreenState();
}

class _ExamTakeScreenState extends State<ExamTakeScreen> {
  bool _loading = true;
  String? _error;
  List<Map<String, dynamic>> _questions = [];
  final Map<String, String?> _choices = {};
  int _index = 0;

  late DateTime _deadline;
  Duration _remaining = Duration.zero;
  Timer? _timer;
  bool _submitting = false;
  bool _timeUp = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final data = await Api.getAttempt(widget.attemptId);
      final qs = (data['questions'] as List).cast<Map<String, dynamic>>();
      for (final q in qs) {
        _choices[q['question_id'] as String] = q['choice'] as String?;
      }
      _deadline = DateTime.parse(data['deadline'] as String).toLocal();
      if (!mounted) return;
      setState(() {
        _questions = qs;
        _loading = false;
      });
      _tick();
      _timer = Timer.periodic(const Duration(seconds: 1), (_) => _tick());
    } on ApiException catch (e) {
      if (mounted) setState(() {
        _error = e.message;
        _loading = false;
      });
    }
  }

  void _tick() {
    if (!mounted || _timeUp) return;
    final left = _deadline.difference(DateTime.now());
    if (left <= Duration.zero) {
      _timer?.cancel();
      setState(() {
        _remaining = Duration.zero;
        _timeUp = true;
      });
      _submit(auto: true);
    } else {
      setState(() => _remaining = left);
    }
  }

  String _fmt(Duration d) {
    final m = d.inMinutes.toString().padLeft(2, '0');
    final s = (d.inSeconds % 60).toString().padLeft(2, '0');
    return '$m:$s';
  }

  Future<void> _choose(String key) async {
    final q = _questions[_index];
    final qid = q['question_id'] as String;
    final previous = _choices[qid];
    // Bấm lại đáp án đã chọn để bỏ chọn.
    final next = previous == key ? null : key;
    setState(() => _choices[qid] = next);
    try {
      await Api.saveChoice(widget.attemptId, qid, next);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _choices[qid] = previous);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _confirmSubmit() async {
    final answered = _choices.values.where((v) => v != null).length;
    final skipped = _questions.length - answered;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Xác nhận nộp bài'),
        content: Text(
          'Bạn đã trả lời $answered câu. Còn $skipped câu chưa trả lời.\n'
          'Sau khi nộp bài sẽ không sửa được đáp án.',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Quay lại')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Nộp bài')),
        ],
      ),
    );
    if (ok == true) await _submit();
  }

  Future<void> _submit({bool auto = false}) async {
    if (_submitting) return;
    setState(() => _submitting = true);
    try {
      await Api.submit(widget.attemptId);
      _timer?.cancel();
      if (!mounted) return;
      Navigator.of(context).pushReplacement(MaterialPageRoute(
        builder: (_) => ResultScreen(attemptId: widget.attemptId, title: widget.title),
      ));
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _submitting = false);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final warning = !_timeUp && _remaining <= _warningAt;
    return PopScope(
      canPop: false,
      child: Scaffold(
        appBar: AppBar(
          title: Text(widget.title, style: const TextStyle(fontSize: 16)),
          automaticallyImplyLeading: false,
          actions: [
            Center(
              child: Container(
                margin: const EdgeInsets.only(right: 16),
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                decoration: BoxDecoration(
                  color: warning ? Colors.red.shade50 : Colors.blue.shade50,
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Text(
                  _fmt(_remaining),
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    color: warning ? Colors.red : Colors.blue.shade800,
                  ),
                ),
              ),
            ),
          ],
        ),
        body: _buildBody(warning),
      ),
    );
  }

  Widget _buildBody(bool warning) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error != null) return Center(child: Text(_error!));
    if (_timeUp) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.timer_off, size: 56, color: Colors.red),
              SizedBox(height: 16),
              Text('Hết giờ', style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold)),
              SizedBox(height: 8),
              Text('Hệ thống đang tự thu bài và chấm điểm...', textAlign: TextAlign.center),
            ],
          ),
        ),
      );
    }

    final q = _questions[_index];
    final qid = q['question_id'] as String;
    final options = (q['options'] as List).cast<Map<String, dynamic>>();
    final passage = q['passage'] as String?;
    final selected = _choices[qid];

    return Column(
      children: [
        if (warning)
          Container(
            width: double.infinity,
            color: Colors.red,
            padding: const EdgeInsets.all(8),
            child: const Text(
              'Còn dưới 5 phút! Bài sẽ tự động được nộp khi hết giờ.',
              textAlign: TextAlign.center,
              style: TextStyle(color: Colors.white),
            ),
          ),
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Câu ${q['number'] ?? q['position']}  (${_index + 1}/${_questions.length})',
                  style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.blue),
                ),
                const SizedBox(height: 12),
                if (passage != null && passage.isNotEmpty) ...[
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: Colors.grey.shade100,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(passage, style: const TextStyle(height: 1.4)),
                  ),
                  const SizedBox(height: 12),
                ],
                Text(q['stem'] as String, style: const TextStyle(fontSize: 16, height: 1.4)),
                const SizedBox(height: 16),
                ...options.map((opt) {
                  final key = opt['key'] as String;
                  final isSelected = selected == key;
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: InkWell(
                      borderRadius: BorderRadius.circular(12),
                      onTap: () => _choose(key),
                      child: Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          border: Border.all(
                            color: isSelected ? Colors.blue : Colors.grey.shade300,
                            width: isSelected ? 2 : 1,
                          ),
                          borderRadius: BorderRadius.circular(12),
                          color: isSelected ? Colors.blue.shade50 : null,
                        ),
                        child: Text('${opt['label']}. ${opt['text']}'),
                      ),
                    ),
                  );
                }),
              ],
            ),
          ),
        ),
        _buildNavigator(),
      ],
    );
  }

  Widget _buildNavigator() {
    return Container(
      padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
      decoration: BoxDecoration(
        color: Colors.white,
        boxShadow: [BoxShadow(color: Colors.black12, blurRadius: 6, offset: const Offset(0, -2))],
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          SizedBox(
            height: 40,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: _questions.length,
              separatorBuilder: (_, __) => const SizedBox(width: 6),
              itemBuilder: (context, i) {
                final answered = _choices[_questions[i]['question_id'] as String] != null;
                final current = i == _index;
                return GestureDetector(
                  onTap: () => setState(() => _index = i),
                  child: Container(
                    width: 36,
                    alignment: Alignment.center,
                    decoration: BoxDecoration(
                      color: answered ? Colors.blue : Colors.grey.shade200,
                      borderRadius: BorderRadius.circular(8),
                      border: current ? Border.all(color: Colors.black, width: 1.5) : null,
                    ),
                    child: Text(
                      '${_questions[i]['number'] ?? _questions[i]['position']}',
                      style: TextStyle(
                        color: answered ? Colors.white : Colors.black87,
                        fontSize: 12,
                      ),
                    ),
                  ),
                );
              },
            ),
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: _index > 0 ? () => setState(() => _index--) : null,
                  child: const Text('Câu trước'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
                  onPressed: _index < _questions.length - 1 ? () => setState(() => _index++) : null,
                  child: const Text('Câu sau'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: FilledButton(
                  onPressed: _submitting ? null : _confirmSubmit,
                  child: Text(_submitting ? 'Đang nộp...' : 'Nộp bài'),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
