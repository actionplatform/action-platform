import unittest
from pathlib import Path

from action_platform.core.context import Context, ScopedSigner


class IdentityTokenTest(unittest.TestCase):
    def test_a_scoped_signer_signs_for_the_stage_of_the_deploy(self):
        signer = ScopedSigner(lambda audience, stage: f"{audience}@{stage}")

        self.assertEqual(
            Context(Path("."), stage="prod", identity=signer).identity_token("sts"),
            "sts@prod",
        )

    def test_a_deploy_without_a_stage_signs_for_no_scope(self):
        signer = ScopedSigner(lambda audience, stage: f"{audience}@{stage}")

        self.assertEqual(
            Context(Path("."), identity=signer).identity_token("sts"), "sts@None"
        )
        self.assertEqual(signer("sts"), "sts@None")

    def test_a_plain_signer_is_called_with_the_audience(self):
        ctx = Context(Path("."), stage="prod", identity=lambda audience: f"{audience}!")

        self.assertEqual(ctx.identity_token("sts"), "sts!")

    def test_nothing_signs_without_an_identity(self):
        self.assertIsNone(Context(Path("."), stage="prod").identity_token("sts"))
