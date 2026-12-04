# 第6回 解答

## 演習

<!-- [tool call] の行は、表示された行をそのまま貼り付けてください。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 1 のツールの名前：
- STEP 2 の [tool call]：
- STEP 3 の [tool call]：
- STEP 4 の [tool call]：
- 気づき・疑問：

## 宿題

<!-- 基礎・実装・発展のどれか1つに取り組めば完了です。 -->

- 取り組んだレベル：**実装**（MCP サーバーに `make_quiz` を追加し、範囲外引数の伝え方を確かめる）

- やったこと：
  - 第3回で作る想定の `make_quiz` は、作業ブランチの `app/tools.py` には無かった。そのため `lectures/03/problem.md` の仕様に合わせて、`app/tools.py` に `make_quiz(lecture: int) -> str` を新しく追加した。用語集から指定回の用語を集め、`random.choice` で1つ選び、`{"question": "「用語」の意味は？", "answer": 定義}` を JSON 文字列で返す。
  - 範囲外（その回の用語が用語集に無いとき。例：第0回・第5回・第99回）は例外にせず、`return` で「第N回の用語は用語集にありません。クイズを作れる回は … です。存在する回を指定してください。」と返すようにした。作れる回は用語集から動的に列挙する。
  - `app/mcp_server.py` で `server.tool()(tools.make_quiz)` として公開した。エージェント側の設定ファイル `app/mcp_servers.json` は変えていない。
  - 確認問題のときにツールが選ばれやすいよう、`app/mcp_agent.py` の `INSTRUCTIONS` に「確認問題やクイズを求められたら make_quiz を使う。」を1行足した。
  - `tests/test_tools.py` と `tests/test_mcp_server.py` に、既存回で問題が返ること・範囲外で分かりやすいメッセージが返ること・MCP 経由で `glossary_make_quiz` が公開され、範囲外でも `[tool return]` 相当でメッセージが戻ることを確かめるテストを追加した。

- 結果（モデルは既定の `gemini-3.5-flash-lite`。`uv run python -m app.mcp_agent` で実行）：
  - `uv run python -m app.mcp_agent --list-tools`（APIキー不要）で、モデルに見えるツールは 2 個だった。`glossary_search_glossary` に加え、`glossary_make_quiz` が増えていた。説明文は docstring、引数は `{"lecture": {"title": "Lecture", "type": "integer"}}`。
  - 範囲内の質問「第2回の確認問題を1問出して」：
    - `[tool call]   glossary_make_quiz({'lecture': 2})`
    - `[tool return] glossary_make_quiz -> {"question": "「量子化」の意味は？", "answer": "モデルの重みを少ないビット数（例：16ビットから4ビット）で表し、メモリ使用量や計算量を減らす技術。精度は少し下がることがある。"}`
    - モデルは問題文だけを出題し、答えはすぐには書かなかった。`[usage] 入力 906 tokens / 出力 61 tokens / モデル応答 2 回`
  - 範囲外の質問「第99回のクイズを作って」（提出する実装＝`return`）：
    - `[tool call]   glossary_make_quiz({'lecture': 99})`
    - `[tool return] glossary_make_quiz -> 第99回の用語は用語集にありません。クイズを作れる回は 第1回, 第2回, 第3回, 第4回, 第6回 です。存在する回を指定してください。`
    - モデルは「クイズを作れるのは第1回、第2回、第3回、第4回、第6回」と、ツールが返した回だけを案内した。`[usage] 入力 895 tokens / 出力 83 tokens / モデル応答 2 回`
  - 同じ質問を、一時的に範囲外で `raise ValueError(同じ文言)` に変えて比べた（確認後、提出用のコードは `return` に戻した）：
    - サーバー側のログには `ValueError` のトレースバックと `UnexpectedToolError: Error executing tool make_quiz` が出た。
    - `[tool call]   glossary_make_quiz({'lecture': 99})`
    - `[tool error]  glossary_make_quiz -> Error executing tool make_quiz`
    - モデルの回答は「第99回は存在しない。第1回〜第15回などの確認問題なら指定してほしい」という内容で、ツールが例外メッセージに含めた「作れる回」の一覧は使われなかった。`[usage] 入力 864 tokens / 出力 88 tokens / モデル応答 2 回`
  - `uv run pytest -q` は `25 passed, 1 warning in 2.43s`（warning は `google.genai.types` の Python 3.17 向け DeprecationWarning で、今回の変更とは無関係）。

- 気づき・疑問：
  - 宿題の説明どおり、`return` したメッセージは `[tool return]` に出て、そのままモデルに渡った。第99回の例では、作れる回の一覧までモデルが使えた。
  - 同じ文言を `raise` にすると `[tool error]` になり、`--trace` に見えたモデルへの内容は `Error executing tool make_quiz` だけだった。こちらが書いた「用語集にありません」「作れる回は…」は、トレース上はモデルに届いていなかった。その結果、モデルは「第1回〜第15回など」と、用語集の実際の範囲（第1・2・3・4・6回。第5回の用語は無かった）とは違う回数を推測した。範囲外を伝えるなら、例外より `return` の方が、理由ごとモデルに渡しやすい。
  - `--trace` の `[tool return]` 表示は、実装（`print_trace`）が内容を 120 文字で切り、さらに常に末尾へ `…` を付けていた。今回の範囲内・範囲外のメッセージはどちらも 120 文字以内だったので、表示上の `…` は省略ではなく、切り捨てではなかった。
  - 用語集を公開する MCP サーバー側だけを増やせば、設定ファイルを変えなくても起動のたびに `glossary_make_quiz` が一覧に出た。基礎の説明と同じ動きだった。
