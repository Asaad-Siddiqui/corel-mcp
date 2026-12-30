# Destination in the portable package -> source in the repository.
# Only these public files and the compiled executable may enter a release.
$files = [ordered]@{
    'README.md' = 'docs/user-guide.md'
    'LICENSE' = 'LICENSE'
    'NOTICE' = 'NOTICE'
    'SECURITY.md' = 'SECURITY.md'
    'example.corel.json' = 'docs/example.corel.json'
    'coreldraw-design/SKILL.md' = 'coreldraw-design/SKILL.md'
    'coreldraw-design/agents/openai.yaml' = 'coreldraw-design/agents/openai.yaml'
}
foreach ($doc in 'clients.md','troubleshooting.md','agent-guide.md','legacy-python.md','claude_desktop_config.example.json','MANUAL_TEST_PLAN.md','desktop-checks.md') {
    $files[$doc] = "docs/$doc"
}
foreach ($topic in 'direction','formats','pages','proof','reconstruction','revision','type','workflow') {
    $path = "coreldraw-design/references/$topic.md"
    $files[$path] = $path
}
$files
