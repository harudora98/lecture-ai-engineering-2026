# 第3回 解答

## 演習

- 第1回（素のLLM）とエージェントの回答の違い：
  - 同じ質問「AIE2026の講座の宿題にある『3レベル』とは何ですか？」を、第1回の `app.ask`（素の LLM）と、この回のエージェントで比べた。
  - 素の LLM は用語集を見ず、「基礎・応用・発展」のような一般的な難易度分けや、AI の使い方の習熟段階を推測して書いた。どれか1つで完了することや、原則として採点しないことには触れなかった。
  - エージェントは先に `search_glossary({'query': '3レベル'})` を呼び、用語集の定義どおり「基礎（講義内容の確認）」「実装（自分でコードを書く）」「発展（調査や試行）」と答え、どれか1つに取り組めば完了で、原則として採点しないことまで含めて返した。最後に関係する回（第1回）も付いていた。

- `--trace` で見えたツール呼び出し（ツール名と引数）：
  - 「3レベル」：`search_glossary({'query': '3レベル'})`
  - 「LoRAとQLoRAの違いは？」：`search_glossary({'query': 'LoRA'})` と `search_glossary({'query': 'QLoRA'})`（同じリクエスト内で並列）
  - 「第2回の内容から確認問題を1問出して」：`make_quiz({'lecture': 2})`。ツールは「過学習」の問題と答えを返し、モデルは問題文だけを出題して、答えはすぐには書かなかった。

- 1つの質問での LLM 呼び出し回数（`requests`）：
  - 上の3つはいずれも `requests=2`（ツールを呼ぶ回 + 回答を作る回）。「LoRAとQLoRA」だけ `tool_calls=2` で、2つの検索を1回のリクエストでまとめて呼んでいた。

- 追加したツールと、docstring に書いた説明：
  - `make_quiz(lecture: int)`：「指定した回の用語集から確認問題を1問作る。『第2回の確認問題を出して』のように、確認問題やクイズを求められたときに使う。」範囲外の回（第0回など）は例外にせず、「第N回の用語は用語集にありません。クイズを作れる回は … です。」と返す。`uv run python -m app.agent --list-tools` で一覧に出ることと、`uv run pytest -q`（ダミー引数での呼び出しを含む）が通ることを確認した。
  - 登録漏れを防ぐため、`INSTRUCTIONS` に「確認問題やクイズを求められたら make_quiz を使う。」を1行足した。

## 宿題

- 取り組んだレベル：**実装**（学習記録を `learning_log/` に保存する `save_learning_log` を、`requires_approval=True` 付きで追加した）。以前提出した基礎（INSTRUCTIONS / docstring を1か所ずつ変えて trace を比べる）の記録は、下に残してある。

- やったこと：
  - `app/tools.py` に `save_learning_log(topic: str, note: str)` を追加し、`learning_log/` に JSON を書くようにした（このフォルダは `.gitignore` 済み）。
  - `app/agent.py` で `agent.tool_plain(tools.save_learning_log, requires_approval=True)` と登録し、`output_type=[str, DeferredToolRequests]` を指定した。CLI では、`result.output` が `DeferredToolRequests` のとき、`approvals` の呼び出しごとに「実行してよいですか？ [y/N]」と聞き、`build_results(approvals=...)` と `message_history=result.all_messages()` を渡してもう一度 `run_sync` する処理を足した。
  - 最初の docstring に「呼ぶ前に利用者の確認を得ること」と書いたところ、モデルはツールを呼ばず、本文で「保存してよろしいでしょうか？」と聞いてきた。承認待ち（`DeferredToolRequests`）まで進まなかった。そこで docstring を「確認を待たずにこのツールを呼ぶ。保存の前の確認はツール側の承認の仕組みで行われる」に直し、`INSTRUCTIONS` にも「学習の記録を残してほしいと言われたら save_learning_log を使う。保存の前に確認が入る。」と書いた。直したあとで、同じ種類の依頼を承認と拒否の両方でやり直した。

- 結果（モデルは既定の `gemini-3.5-flash-lite`。実行ログ: `lectures/03/hw03_impl_results.txt`）：
  - 承認（標準入力に `y`）：
    - `[approval] save_learning_log({'note': 'JSONの形式は学習で身につくが、知らないことへの判断は保証されない', 'topic': 'LoRA'})`
    - 承認したあと、`[tool return] save_learning_log -> 保存しました: 20261130_170930.json`
    - モデルは「学習ログを保存しました。」と返した。`learning_log/20261130_170930.json` に、指定した topic と note が入っていることを確認した（このファイルは提出に含めていない）。
  - 拒否（標準入力に `n`）：
    - `[approval] save_learning_log({'note': 'これは保存したくない内容です。', 'topic': 'テスト拒否'})`
    - `[tool return] save_learning_log -> The tool call was denied.`
    - モデルは「学習の記録（主題：テスト拒否）の保存は拒否されました。」と返した。`learning_log/` に拒否した側のファイルは増えていなかった。
  - `uv run pytest -q` は 18 件成功（ツールの単体テストと、承認付きツールを足しても `test_agent` が落ちないことの確認を含む）。

- 気づき・疑問：
  - 「確認してから保存する」をモデルへの説明文に書くと、モデルはツールを呼ばずに会話の中で確認しようとした。Pydantic AI の `requires_approval=True` は、ツールを呼んだあとで実行を止める仕組みなので、モデルがツールを呼ばないと承認の流れに入れない。確認を誰がするのか（モデルの会話か、ツールの実行前か）を、docstring と INSTRUCTIONS で分ける必要があると思った。
  - 承認した場合はファイルが残り、拒否した場合は `The tool call was denied.` がモデルに戻って、保存しなかった旨を利用者が分かる言葉で返してくれた。取り消しにくい操作を、モデルの自制ではなく実行前の確認で止める意味が分かった。
  - 基礎で調べた「指示を書く場所が1か所ではない」こととつながっていて、実装でも docstring の1文でツールの呼ばれ方自体が変わった。

### 基礎（以前の提出）

- やったこと：
  - `app/agent.py` の INSTRUCTIONS と `app/tools.py` の `search_glossary` の docstring を **1か所ずつ** 変え、同じ2つの質問を trace 付きで実行して比べた（モデル: gemini-3.5-flash-lite）。
  - 変えたものは次の3パターン（実行用スクリプト: `scripts/hw03_compare.py`、実行ログ: `lectures/03/hw03_results.txt`。`app/` を手で書き換えるのと同じ内容のエージェントを組み立て直して実行）。
    - A ベースライン：変更なし
    - B INSTRUCTIONS から「必ず search_glossary で用語集を確認する」の行を削除
    - C docstring の「query には調べたい用語を1つだけ入れる（例: "LoRA"）」を「まとめて入れる（例: "LoRA QLoRA"）」に変更
  - 質問：Q1「LoRAとQLoRAの違いは？」／Q2「AIE2026の講座で使う「lecNN-start タグ」とは何ですか？」
- 結果：

| パターン | 質問 | ツール呼び出し（引数） | tool_calls | requests | input_tokens |
|---|---|---|---|---|---|
| A ベースライン | Q1 | `search_glossary("LoRA")`, `search_glossary("QLoRA")` | 2 | 2 | 1198 |
| A ベースライン | Q2 | `search_glossary("lecNN-start タグ")` | 1 | 2 | 785 |
| B 検索ルール削除 | Q1 | `search_glossary("LoRA")`, `search_glossary("QLoRA")` | 2 | 2 | 1150 |
| B 検索ルール削除 | Q2 | `search_glossary("lecNN-start タグ")` | 1 | 2 | 737 |
| C docstring「まとめて」 | Q1 | `search_glossary("LoRA QLoRA")` | **1** | 2 | **893** |
| C docstring「まとめて」 | Q2 | `search_glossary("lecNN-start タグ")` | 1 | 2 | 787 |

  - B：検索ルールの行を消しても、**どちらの質問でも検索してから答えた**。回答の内容もほぼ同じで、最後に関係する回（Q1は第2回、Q2は第1回）も付いていた。入力トークンが約50減ったのは、INSTRUCTIONS が1行短くなった分。
  - C：Q1 で検索が **2回から1回** に減り、引数が `"LoRA QLoRA"` になった。`search_glossary` は空白を除いて正規化し、部分一致（名前が3文字以上で、検索語に含まれるもの）も拾うので、`"loraqlora"` から LoRA と QLoRA の両方が見つかり、回答の質は変わらなかった。入力トークンは 1198 から 893 に減った（ツールの結果を2回分モデルに戻さなくて済むため）。Q2 はもともと用語が1つなので変化なし。
  - どのパターンでも requests は2（ツールを呼ぶ回 + 回答を作る回）。A の Q1 は2つの検索を1回のリクエストで並列に呼んでいた。
- 気づき・疑問：
  - INSTRUCTIONS から「必ず search_glossary で確認する」を消したら、さすがに検索しなくなるだろうと思っていたけど、普通に検索してから答えていてびっくりした。よく見たら docstring のほうにも「答える前に使うこと」と書いてあったので、たぶんそっちを読んで検索したんだと思う。指示を書く場所が1か所じゃないので、片方だけ消しても意味がないことがあるんだなと思った。次は docstring のほうも消して試してみたい。
  - 逆に、docstring を「まとめて入れる」に1文変えただけで、検索が2回から1回になって、引数も "LoRA QLoRA" になった。docstring はただの説明だと思っていたけど、モデルにとっては「こう使ってね」という指示になっているんだなと実感した。
  - ただ、今回まとめて検索してもうまくいったのは、LoRA が QLoRA の中に含まれていたからだと思う。「RAG と LoRA」みたいに全然違う用語をまとめたら、ちゃんと両方見つかるのかはちょっと怪しい（まだ試していない）。回数を減らせても、答えがおかしくなったら意味がないので、ツールの中身と docstring を合わせて考えないといけないと思った。
  - あと、それぞれ1回しか実行していないので、たまたまこうなっただけかもしれない。何回か回してみて、毎回同じになるのかも確かめたほうがいいのかなと思った。
