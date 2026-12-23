import 'package:flutter_test/flutter_test.dart';
import 'package:schematix_app/core/formatters.dart';

void main() {
  group('SchemaTix formatters', () {
    test('validates email addresses correctly', () {
      expect(isValidEmail('dev@schematix.ai'), isTrue);
      expect(isValidEmail('invalid-email'), isFalse);
      expect(isValidEmail(''), isFalse);
    });

    test('computes initials safely', () {
      expect(getInitials('Manasa Rubini'), 'MR');
      expect(getInitials('Alex'), 'AL');
      expect(getInitials(''), 'U');
    });
  });
}
