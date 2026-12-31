import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

final rows = <String, Map<String, dynamic>>{};
void observe(String name, String scope, bool passed) {
  final row = rows.putIfAbsent(
    name,
    () => {
      'id': 'flutter',
      'track': 'native',
      'name': name,
      'version': '3.50.4',
      'scenario': 'Flutter widget test. $scope',
      'expected': 'true',
      'actual': <String>[],
    },
  );
  row['actual'].add(passed.toString());
}

void main() {
  for (int i = 0; i < 2; i++) {
    testWidgets('Extra desktop controls $i', (tester) async {
      final key = GlobalKey();
      Widget tree(TextDirection dir) => Directionality(
        textDirection: dir,
        child: Align(
          alignment: AlignmentDirectional.centerStart,
          child: SizedBox(key: key, width: 20, height: 20),
        ),
      );
      await tester.pumpWidget(tree(TextDirection.ltr));
      final first = tester.getTopLeft(find.byKey(key));
      await tester.pumpWidget(tree(TextDirection.rtl));
      final second = tester.getTopLeft(find.byKey(key));
      observe(
        'Right-to-left layout',
        'Switch text direction and check that a start-aligned child moves from the left edge to the right edge.',
        first.dx == 0 &&
            second.dx ==
                tester.view.physicalSize.width / tester.view.devicePixelRatio -
                    20,
      );
      final seen = <AppLifecycleState>[];
      final listener = AppLifecycleListener(onStateChange: seen.add);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
      tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      listener.dispose();
      observe(
        'Application lifecycle',
        'Deliver simulated inactive and resumed states and check the AppLifecycleListener callback order.',
        seen.length == 2 &&
            seen[0] == AppLifecycleState.inactive &&
            seen[1] == AppLifecycleState.resumed,
      );
      final messages = <String>[];
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.menu,
        (call) async {
          if (call.method == 'Menu.setMenus')
            messages.add(json.encode(call.arguments));
          return null;
        },
      );
      await tester.pumpWidget(
        PlatformMenuBar(
          menus: [
            PlatformMenu(
              label: 'File',
              menus: [PlatformMenuItem(label: 'Read', onSelected: () {})],
            ),
          ],
          child: const SizedBox(),
        ),
      );
      await tester.pump();
      observe(
        'Native menus',
        'Build a PlatformMenuBar and inspect the File and Read labels serialized to the mock menu channel. No macOS menu opened.',
        messages.any((s) => s.contains('File') && s.contains('Read')),
      );
      await tester.pumpWidget(const SizedBox());
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.menu,
        null,
      );
    });
  }
  tearDownAll(
    () =>
        File(Platform.environment['CHECKS_OUT']!)
            .writeAsStringSync(jsonEncode(rows.values.toList())),
  );
}
