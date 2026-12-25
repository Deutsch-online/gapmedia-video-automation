import copy
import importlib.util
import unittest
from pathlib import Path
from unittest.mock import Mock

spec = importlib.util.spec_from_file_location('recovery', Path(__file__).parents[1] / 'ai-cast/recover-cinematic-episode46.py')
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


def fixture():
    return {'next_episode': 46, 'history': [], 'deliveries': {}, 'attempts': {r.DATE: 1},
            'pending': {'plan': {'episode': 46, 'story_id': r.STORY}, 'date': r.DATE, 'status': 'dispatching',
                        'platform': 'tiktok', 'file': r.FILES['tiktok'], 'platform_files': dict(r.FILES), 'platform_receipts': {}}}


class RecoveryTests(unittest.TestCase):
    def test_receipt_is_checkpointed_before_next_send_and_dedupes(self):
        state = fixture(); saved = []
        def bot(action, file=None, platform=None):
            if action == 'verify': return {'ok': True}
            self.assertEqual(saved[-1]['pending']['status'], 'dispatching')
            self.assertIn(platform, saved[-1]['pending']['recovery_46']['attempted'])
            if platform == 'instagram': self.assertEqual(saved[-1]['pending']['platform_receipts'], {'tiktok': 111})
            return {'message_id': 111 if platform == 'tiktok' else 112}
        r.recover(state, lambda s: saved.append(copy.deepcopy(s)), bot, Mock())
        self.assertIsNone(state['pending']); self.assertEqual(state['next_episode'], 47)
        self.assertEqual(state['deliveries'][r.DATE]['platforms'], {'tiktok': 111, 'instagram': 112})
        self.assertEqual(state['attempts'], {r.DATE: 1})
        self.assertEqual(state['history'], [{'episode': 46, 'story_id': r.STORY}])
        again = Mock(); r.recover(state, Mock(), again, Mock()); again.assert_not_called()

    def test_unknown_send_never_replays_even_after_restart(self):
        state = fixture(); saved = []
        bot = Mock(side_effect=[{'ok': True}, RuntimeError('timeout')])
        with self.assertRaisesRegex(RuntimeError,'timeout'):
            r.recover(state, lambda s: saved.append(copy.deepcopy(s)), bot, Mock())
        self.assertEqual(saved[-1]['pending']['status'], 'dispatching')
        self.assertEqual(state['deliveries'], {}); self.assertEqual(state['next_episode'], 46)
        second = Mock()
        with self.assertRaises(RuntimeError): r.recover(saved[-1], Mock(), second, Mock())
        second.assert_not_called()

    def test_missing_receipt_or_mismatched_hash_stops(self):
        state = fixture(); b = Mock()
        with self.assertRaises(RuntimeError): r.recover(state, Mock(), b, Mock(side_effect=RuntimeError('hash')))
        b.assert_not_called()
        b = Mock(side_effect=[{'ok': True}, {}])
        with self.assertRaises(RuntimeError): r.recover(state, Mock(), b, Mock())
        self.assertEqual(b.call_count, 2); self.assertEqual(state['deliveries'], {})


if __name__ == '__main__': unittest.main()
