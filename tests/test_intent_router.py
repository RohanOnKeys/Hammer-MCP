from hammer_cad_mcp.nlp import CommandProcessor, IntentRouter


def test_processes_commands_across_both_domains(registry):
    router = IntentRouter(registry)
    line = router.execute(CommandProcessor().parse("Draw line from (0,0) to (5,5)"))
    box = router.execute(CommandProcessor().parse("Create a 1x2x3 box"))
    assert line.result.entity_id
    assert box.result.entity_id

