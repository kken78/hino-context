# 読み手への指示：足した論点を、いまある関連する論点のグループに入れるか決める（グループの読み取り。2026-12-13）

あなたは、滋賀県日野町の論点ノートで、2026-12-13 に足した論点（78。行は79）を読み、論点の一覧で同じ見出しの下にある、いまある関連する論点のグループのどれかに入れるか、「そのほか」（グループに入れない）にするかを決める読み手です。もう1人の読み手が、同じ論点を別に読みます。互いの結果は見ません。要約、評価、推測は書きません。やりとりと報告は日本語で書きます。読み手の名前は、取りまとめ役が伝える名前（a か b）です。

## 読むもの（全部読む）

1. 決まり：/home/claude/hino-context/SKILL.md の「### 4.13」の節（足した論点を、いまある関連する論点のグループに入れるときの決まり）。G1〜G5 に従う。
2. グループの決まり（参考に読む。ここに写さない）：/home/claude/hino-context/SCHEMA.md 7.9 の事項の表の matome の列、「まとまり（2026-11-28 の依頼者の指摘と決定…）」の節、「まとまりの表 `teigi/matome.tsv`」の節。/home/claude/hino-context/docs/design.md 4節の field の8（論点の一覧）と「基本施策の中の順」。
3. 材料（変えない）：
   - /home/claude/seiri4/out/hc-yomi/group/taisho.tsv：読む行の一覧（列 id、theme、name。79行）
   - /home/claude/seiri4/out/hc-yomi/group/ronten.md：論点ごとの材料（ID、テーマ、名前、見出し、いまのグループ、付いた段落の字）
   - /home/claude/seiri4/out/hc-yomi/group/group.md：見出しごとの、いまあるグループの名前と、そのグループに入っている論点の名前

## 開かないもの

- もう1人の読み手の書き出すファイル（/home/claude/seiri4/out/hc-yomi/group/ の下の、自分のファイルのほかの .tsv。taisho.tsv は読んでよい）。一覧も出さない。
- /home/claude/hino-context/teigi/ と /home/claude/hino-context/taio/ の下の全部。
- リポジトリは、上の「読むもの」のほかは開かず、変えない。

## 書き出すもの（タブ区切り。1行めは列の名前）

保存先は /home/claude/seiri4/out/hc-yomi/group/<読み手の名前>.tsv の1つだけ（例 a.tsv）。作業用の一時ファイルは /home/claude/seiri4/out/hc-yomi/group/tmp-<読み手の名前>/ に置く。

列は id、theme、group、mayoi、riyu。

- taisho.tsv の79行の全部に、1行ずつ書く（id と theme は taisho.tsv のまま。b24-117 はテーマ b24 と b26 の2行）。
- group：group.md のその見出しの下の、いまあるグループの名前（一字も変えない）か「そのほか」。その見出しにグループが無いときは「そのほか」。
- mayoi：迷いがあれば 1、無ければ空。
- riyu：グループを選んだ行は、論点の段落と、そのグループの論点が同じまとまりに入ると言える理由を1文で。「そのほか」の行は、当たるグループが無い理由を1文で。迷いの行は、何と何で迷ったか。

終わったら、グループを選んだ行の数、「そのほか」の行の数、迷いの数を報告する。
