import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:isolate';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

final rows = <String, Map<String, dynamic>>{};
void record(String name, String scenario, Object expected, Object? observed) {
  final row = rows.putIfAbsent(
    name,
    () => {
      'id': 'flutter',
      'track': 'native',
      'name': name,
      'version': '3.50.4',
      'scenario': scenario,
      'expected': '$expected',
      'actual': <String>[],
    },
  );
  row['actual'].add('$observed');
}

void main() {
  for (int trial = 0; trial < 2; trial++) {
    test('Desktop Dart trial $trial', () async {
      final dir = await Directory.systemTemp.createTemp('index-flutter');
      try {
        final file = File('${dir.path}/a');
        await file.writeAsString('sample');
        record(
          'File system API',
          'Write and read a temporary file through dart:io in the Flutter test engine.',
          'sample',
          await file.readAsString(),
        );
      } finally {
        await dir.delete(recursive: true);
      }
      final result = await Isolate.run(() => 6 * 7);
      record(
        'Background tasks',
        'Compute a result on another Dart isolate using Isolate.run.',
        42,
        result,
      );
    });
    testWidgets('Desktop widgets trial $trial', (tester) async {
      Widget wrap(Widget child) => MaterialApp(home: Scaffold(body: child));
      final view = tester.view;
      view.devicePixelRatio = 2;
      view.physicalSize = const Size(1280, 960);
      addTearDown(view.resetDevicePixelRatio);
      addTearDown(view.resetPhysicalSize);
      final keyboard = FocusNode();
      final field = TextEditingController();
      final sem = tester.ensureSemantics();
      bool pressed = false;
      await tester.pumpWidget(
        MaterialApp(
          themeMode: ThemeMode.dark,
          darkTheme: ThemeData.dark(),
          home: Scaffold(
            body: TextField(
              focusNode: keyboard,
              controller: field,
              onSubmitted: (_) => pressed = true,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      final ctx = tester.element(find.byType(TextField));
      record(
        'Dark theme',
        'Read the active Material theme from a rendered text field.',
        Brightness.dark,
        Theme.of(ctx).brightness,
      );
      record(
        'High DPI',
        'Simulate a 1280 by 960 display at scale 2 in the widget test view and measure logical width.',
        640,
        MediaQuery.sizeOf(ctx).width.toInt(),
      );
      await tester.tap(find.byType(TextField));
      await tester.pump();
      record(
        'Focus management',
        'Tap an editable widget in the test engine and check its FocusNode.',
        true,
        keyboard.hasFocus,
      );
      await tester.enterText(find.byType(TextField), 'abc');
      record(
        'Text input',
        'Inject text through the widget test keyboard and read the field controller.',
        'abc',
        field.text,
      );
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await tester.pump();
      record(
        'UI testing',
        'Submit a field through the widget test input connection and observe onSubmitted.',
        true,
        pressed,
      );
      await tester.pumpWidget(const SizedBox());
      keyboard.dispose();
      field.dispose();
      bool key = false;
      await tester.pumpWidget(
        wrap(
          KeyboardListener(
            focusNode: FocusNode(),
            autofocus: true,
            onKeyEvent: (e) {
              if (e.logicalKey == LogicalKeyboardKey.keyX && e is KeyDownEvent)
                key = true;
            },
            child: const Text('keys'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.sendKeyEvent(LogicalKeyboardKey.keyX);
      record(
        'Keyboard events',
        'Send a synthetic X keypress and observe a key-down event in KeyboardListener.',
        true,
        key,
      );
      bool enabled = false;
      await tester.pumpWidget(
        wrap(
          StatefulBuilder(
            builder: (c, set) => Switch(
              value: enabled,
              onChanged: (v) => set(() => enabled = v),
            ),
          ),
        ),
      );
      await tester.tap(find.byType(Switch));
      await tester.pumpAndSettle();
      record(
        'Switch controls',
        'Tap a Material Switch and inspect the rebuilt state.',
        true,
        tester.widget<Switch>(find.byType(Switch)).value,
      );
      final semantic = tester.getSemantics(find.byType(Switch));
      record(
        'Accessible roles',
        'Read the switch state in Flutter’s semantics tree. No OS screen reader is involved.',
        true,
        semantic.getSemanticsData().hasFlag(ui.SemanticsFlag.hasToggledState),
      );
      final sc = ScrollController();
      final indices = <int>{};
      await tester.pumpWidget(
        wrap(
          ListView.builder(
            controller: sc,
            itemCount: 1000,
            itemExtent: 48,
            itemBuilder: (ctx, i) {
              indices.add(i);
              return Text('Item $i');
            },
          ),
        ),
      );
      await tester.pumpAndSettle();
      record(
        'Virtualized lists',
        'Build 1,000 fixed-height rows and check that only an initial subset is constructed.',
        true,
        indices.isNotEmpty && indices.length < 100,
      );
      await tester.drag(find.byType(ListView), const Offset(0, -280));
      await tester.pumpAndSettle();
      record(
        'Scroll views',
        'Drag a ListView and inspect its new offset.',
        true,
        sc.offset > 0,
      );
      await tester.pumpWidget(const SizedBox());
      sc.dispose();
      String? payload;
      await tester.pumpWidget(
        wrap(
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceAround,
            children: [
              const Draggable<String>(
                data: 'note',
                feedback: Text('moving'),
                child: Text('source'),
              ),
              DragTarget<String>(
                builder: (c, candidates, rejected) => const SizedBox(
                  width: 140,
                  height: 100,
                  child: Text('destination'),
                ),
                onAcceptWithDetails: (d) {
                  payload = d.data;
                },
              ),
            ],
          ),
        ),
      );
      final from = tester.getCenter(find.text('source'));
      final to = tester.getCenter(find.byType(DragTarget<String>));
      await tester.dragFrom(from, to - from);
      await tester.pumpAndSettle();
      record(
        'Drag and drop',
        'Move a string between two widgets through a simulated pointer drag.',
        'note',
        payload,
      );
      final anim = AnimationController(
        vsync: tester,
        duration: const Duration(milliseconds: 200),
      );
      anim.forward();
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
      record(
        'Animation',
        'Advance a 200 ms animation controller by 100 ms using the widget clock.',
        '0.50',
        anim.value.toStringAsFixed(2),
      );
      anim.dispose();
      int ticks = 0;
      final timer = Timer.periodic(const Duration(milliseconds: 10), (_) {
        ticks++;
      });
      await tester.pump(const Duration(milliseconds: 35));
      timer.cancel();
      record(
        'UI timers',
        'Advance the widget test clock 35 ms with a periodic 10 ms Dart Timer.',
        3,
        ticks,
      );
      final keyBoundary = GlobalKey();
      await tester.pumpWidget(
        wrap(
          RepaintBoundary(
            key: keyBoundary,
            child: const SizedBox(
              width: 60,
              height: 30,
              child: ColoredBox(color: Color(0xff20b070)),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      final boundary =
          keyBoundary.currentContext!.findRenderObject()
              as RenderRepaintBoundary;
      final picture = await tester.runAsync(
        () => boundary.toImage(pixelRatio: 2),
      );
      record(
        'Screenshot automation',
        'Render a 60 by 30 widget subtree at scale 2 and read the image dimensions.',
        '120x60',
        '${picture!.width}x${picture.height}',
      );
      await tester.pumpWidget(wrap(RawImage(image: picture)));
      record(
        'Images',
        'Display a generated image in a RawImage widget and inspect its source width.',
        120,
        tester.widget<RawImage>(find.byType(RawImage)).image!.width,
      );
      await tester.pumpWidget(const SizedBox());
      picture.dispose();
      const channel = MethodChannel('index.desktop.probe');
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        (call) async => call.method == 'add' ? call.arguments + 1 : null,
      );
      record(
        'Platform channels',
        'Send a method call through the test binary messenger to a Dart stub. This excludes the native host.',
        42,
        await channel.invokeMethod<int>('add', 41),
      );
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        channel,
        null,
      );
      sem.dispose();
    });
  }
  tearDownAll(() {
    File(Platform.environment['CHECKS_OUT']!)
        .writeAsStringSync(jsonEncode(rows.values.toList()));
  });
}
