# 知见 Seenical 知识库

知识库采用 GitBook 3.2.3。通过 `LANGS.md` 和各语言目录中的 `README.md`、`SUMMARY.md` 编辑内容，站点的发布路径沿用 `seenical.json`。根配置和各语言的 `book.json` 继续保存插件和品牌设置。

在对应语言目录添加 Markdown，在 `SUMMARY.md` 中设置显示名称与顺序。栏目首页使用该目录的 `README.md`。构建时，根目录和子目录会列出直接下级文章与栏目，摘要取自文章说明或首段，每页显示六项。同一路径的译文互相链接，尚无译文时会返回目标语言中最近的栏目。机器维护的目录不参与读者导航。

页首使用各语言配置的 Logo。若配置的是本地图片，可在同一目录提供带 `-dark` 后缀的深色版本，例如 `assets/logo-dark.png`。阅读外观默认跟随操作系统，读者也可以在外观菜单中选择明亮或黑暗模式。

使用仓库工作流指定的 Node 10 和 GitBook CLI，运行 `gitbook install` 后执行 `make build`。最终静态网站位于 `.build/_book/`。运行 `make serve` 可在本机 4000 端口预览，`make package` 可生成发布包。
