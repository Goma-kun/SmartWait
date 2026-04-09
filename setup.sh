#!/bin/bash
set -e

echo "=== SmartWait セットアップ ==="

# Python3確認
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 が見つかりません。https://python.org からインストールしてください。"
    exit 1
fi

# pip で依存ライブラリをインストール
echo "📦 依存ライブラリをインストール中..."
pip3 install -r requirements.txt

echo ""
echo "✅ セットアップ完了！"
echo ""
echo "起動方法："
echo "  python3 app.py"
echo ""
echo "注意："
echo "  - 初回起動時に「Reminders へのアクセス」許可ダイアログが出ます → 許可してください"
echo "  - メニューバーに ⏸ が表示されれば起動成功です"
echo "  - Claude Code が作業を始めると自動的に ⚡ に変わりタスクが提示されます"
