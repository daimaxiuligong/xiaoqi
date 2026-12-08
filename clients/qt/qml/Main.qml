import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 1280
    height: 800
    visible: true
    title: tr("appTitle")
    color: cBg

    // —— 主题（浅色默认）——
    property bool dark: false
    property string lang: "zh"   // zh | en

    readonly property color cBg: dark ? "#151a1c" : "#f4f7f6"
    readonly property color cElev: dark ? "#1c2326" : "#ffffff"
    readonly property color cSoft: dark ? "#242c30" : "#eaf1ef"
    readonly property color cLine: dark ? "#2a3338" : "#d5e0dc"
    readonly property color cText: dark ? "#e8eef0" : "#152824"
    readonly property color cMuted: dark ? "#9aa7ab" : "#5a6f69"
    readonly property color cFaint: dark ? "#6e7c81" : "#7f918b"
    readonly property color cAccent: dark ? "#2bb8a8" : "#0f8f86"
    readonly property color cAccentInk: dark ? "#06201c" : "#ffffff"
    readonly property color cOk: dark ? "#3dcf9a" : "#0f9f6e"
    readonly property color cDanger: dark ? "#f05d7c" : "#d9485f"

    property int viewIndex: 0
    property string boardIp: "127.0.0.1"
    property string wsUrl: "ws://127.0.0.1:9090"
    property string mjpegUrl: "http://127.0.0.1:8081/stream.mjpg"
    property var actionList: []
    property var displayActions: []
    property string motionFilter: "all"
    property string motionQuery: ""
    property string pendingActionId: ""
    property string pendingActionLabel: ""
    property var pendingDefaults: ({})
    property var chatMessages: []

    function normalizeHost(raw) {
        var s = (raw || "").trim()
        if (!s) return "127.0.0.1"
        s = s.replace(/^https?:\/\//i, "").replace(/^wss?:\/\//i, "")
        s = s.split("/")[0]
        if ((s.match(/:/g) || []).length === 1) s = s.split(":")[0]
        return s || "127.0.0.1"
    }

    function applyHost(raw) {
        var host = normalizeHost(raw)
        boardIp = host
        wsUrl = "ws://" + host + ":9090"
        mjpegUrl = "http://" + host + ":8081/stream.mjpg"
        return host
    }

    function tr(key) {
        var zh = {
            appTitle: "小栖 · 伙伴控制台",
            brandSub: "家庭伙伴",
            pageControl: "操控",
            pageMotion: "动作",
            pageChat: "对话",
            pageLog: "诊断",
            connect: "连接",
            disconnect: "断开",
            settings: "设置",
            estop: "急停",
            online: "已连接",
            offline: "未连接",
            dialog: "对话",
            motion: "动作",
            emotion: "情绪",
            camera: "视频",
            link: "链路",
            openVideo: "打开视频",
            closeVideo: "关闭画面",
            listen: "听我说",
            interrupt: "打断",
            send: "发送",
            chatPh: "跟小栖说点什么…",
            search: "搜索动作…",
            all: "全部",
            basic: "基础",
            show: "表现",
            arm: "手臂",
            motionHint: "点选后确认再下发",
            chatHint: "文字发到板上对话节点",
            connectTitle: "连接小栖",
            connectHint: "只需填写板子 IP，控制口与视频会自动生成。",
            boardIp: "板子 IP",
            boardIpPh: "例如 192.168.1.20",
            autoEndpoints: "将自动使用",
            theme: "主题",
            light: "浅色",
            dark: "深色",
            language: "语言",
            save: "保存",
            cancel: "取消",
            estopTitle: "紧急停止",
            estopHint: "取消当前动作并回正姿。拖动滑块确认。",
            estopNow: "立即急停",
            actionTitle: "执行动作",
            run: "执行",
            noVideo: "等待画面\n打开视频后才会采集",
            connectGo: "连接并进入操控"
        }
        var en = {
            appTitle: "Xiaoqi · Companion",
            brandSub: "Home companion",
            pageControl: "Control",
            pageMotion: "Motion",
            pageChat: "Chat",
            pageLog: "Diagnostics",
            connect: "Connect",
            disconnect: "Disconnect",
            settings: "Settings",
            estop: "E-Stop",
            online: "Online",
            offline: "Offline",
            dialog: "Dialog",
            motion: "Motion",
            emotion: "Emotion",
            camera: "Camera",
            link: "Link",
            openVideo: "Open video",
            closeVideo: "Close",
            listen: "Listen",
            interrupt: "Interrupt",
            send: "Send",
            chatPh: "Say something…",
            search: "Search motions…",
            all: "All",
            basic: "Basic",
            show: "Show",
            arm: "Arms",
            motionHint: "Confirm before sending",
            chatHint: "Text goes to onboard dialog",
            connectTitle: "Connect Xiaoqi",
            connectHint: "Enter the board IP only. Control and video URLs are filled automatically.",
            boardIp: "Board IP",
            boardIpPh: "e.g. 192.168.1.20",
            autoEndpoints: "Will use",
            theme: "Theme",
            light: "Light",
            dark: "Dark",
            language: "Language",
            save: "Save",
            cancel: "Cancel",
            estopTitle: "Emergency stop",
            estopHint: "Cancel motion and return home. Drag slider to confirm.",
            estopNow: "Stop now",
            actionTitle: "Run motion",
            run: "Run",
            noVideo: "Waiting for video\nCapture starts after open",
            connectGo: "Connect & open Control"
        }
        var pack = root.lang === "en" ? en : zh
        return pack[key] || key
    }

    function loadActions() {
        // C++ 注入 actionsPayload，避免 QML XHR 读 qrc 失败导致动作页空白
        if (typeof actionsPayload !== "undefined" && actionsPayload && actionsPayload.actions)
            actionList = actionsPayload.actions
        else
            actionList = []
        refreshDisplayActions()
    }

    function guessGroup(id) {
        if (["hand_wave","hands_up","hands_down","windmill"].indexOf(id) >= 0) return "arm"
        if (["home","walk","turn","jump","sit","bend","updown","shake_leg"].indexOf(id) >= 0) return "basic"
        return "show"
    }

    function filteredActions() {
        var out = []
        for (var i = 0; i < actionList.length; ++i) {
            var a = actionList[i]
            var g = guessGroup(a.id)
            if (motionFilter !== "all" && g !== motionFilter) continue
            var q = motionQuery.trim().toLowerCase()
            var label = (lang === "en" ? (a.labelEn || a.id) : a.label)
            if (q && (label + a.id).toLowerCase().indexOf(q) < 0) continue
            out.push({ id: a.id, label: label, defaults: a.defaults || {} })
        }
        return out
    }

    function refreshDisplayActions() {
        displayActions = filteredActions()
    }

    onMotionFilterChanged: refreshDisplayActions()
    onMotionQueryChanged: refreshDisplayActions()
    onLangChanged: refreshDisplayActions()

    function pushChat(role, text) {
        var next = chatMessages.slice(0)
        next.push({ role: role, text: text })
        if (next.length > 40) next = next.slice(next.length - 40)
        chatMessages = next
    }

    Component.onCompleted: {
        loadActions()
        connectDialog.open()
    }

    header: Rectangle {
        height: 56
        color: root.cElev
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: root.cLine }

        RowLayout {
            anchors.fill: parent
            anchors.margins: 8
            spacing: 8

            Row {
                spacing: 8
                Rectangle {
                    width: 34; height: 34; radius: 10; color: root.cAccent
                    Text { anchors.centerIn: parent; text: "栖"; color: root.cAccentInk; font.bold: true }
                }
                Column {
                    Text { text: "小栖"; color: root.cText; font.bold: true; font.pixelSize: 15 }
                    Text { text: root.tr("brandSub"); color: root.cMuted; font.pixelSize: 11 }
                }
            }

            Row {
                id: tabs
                spacing: 4
                visible: root.width >= 720
                Repeater {
                    model: [
                        { t: "pageControl", i: 0 },
                        { t: "pageMotion", i: 1 },
                        { t: "pageChat", i: 2 },
                        { t: "pageLog", i: 3 }
                    ]
                    delegate: Button {
                        text: root.tr(modelData.t)
                        onClicked: root.viewIndex = modelData.i
                        background: Rectangle {
                            radius: 8
                            color: root.viewIndex === modelData.i ? root.cSoft : "transparent"
                            border.color: root.viewIndex === modelData.i ? root.cLine : "transparent"
                        }
                        contentItem: Text {
                            text: parent.text; color: root.cText; font.bold: true; font.pixelSize: 13
                            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                        }
                        leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                    }
                }
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                radius: 12
                color: root.cSoft
                border.color: root.cLine
                implicitHeight: 28
                implicitWidth: statusRow.implicitWidth + 16
                Row {
                    id: statusRow
                    anchors.centerIn: parent
                    spacing: 6
                    Rectangle { width: 8; height: 8; radius: 4; color: bridge.connected ? root.cOk : root.cFaint; anchors.verticalCenter: parent.verticalCenter }
                    Text { text: bridge.connected ? root.tr("online") : root.tr("offline"); color: bridge.connected ? root.cOk : root.cMuted; font.pixelSize: 12 }
                }
            }

            Button {
                text: root.lang === "zh" ? "EN" : "中文"
                onClicked: root.lang = root.lang === "zh" ? "en" : "zh"
                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; font.bold: true }
                leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
            }
            Button {
                text: root.dark ? root.tr("light") : root.tr("dark")
                onClicked: root.dark = !root.dark
                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; font.bold: true }
                leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
            }
            Button {
                text: root.tr("connect")
                onClicked: connectDialog.open()
                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; font.bold: true }
                leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
            }
            Button {
                text: root.tr("estop")
                onClicked: estopDialog.open()
                background: Rectangle { radius: 8; color: Qt.rgba(root.cDanger.r, root.cDanger.g, root.cDanger.b, 0.12); border.color: Qt.rgba(root.cDanger.r, root.cDanger.g, root.cDanger.b, 0.35) }
                contentItem: Text { text: parent.text; color: root.cDanger; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12; font.bold: true }
                leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
            }
        }
    }

    StackLayout {
        anchors.fill: parent
        currentIndex: root.viewIndex

        // 操控
        Item {
            RowLayout {
                anchors.fill: parent
                spacing: 0
                Rectangle {
                    Layout.preferredWidth: root.width >= 900 ? 210 : (root.width >= 720 ? 168 : 0)
                    Layout.fillHeight: true
                    color: root.cElev
                    visible: root.width >= 720
                    border.color: root.cLine
                    Column {
                        anchors.fill: parent; anchors.margins: 10; spacing: 8
                        Repeater {
                            model: [
                                { k: "dialog", v: bridge.dialog },
                                { k: "motion", v: bridge.motion },
                                { k: "emotion", v: bridge.emotion },
                                { k: "camera", v: bridge.camera },
                                { k: "link", v: bridge.connected ? root.tr("online") : root.tr("offline") }
                            ]
                            delegate: Rectangle {
                                width: parent.width; height: 56; radius: 10
                                color: root.cSoft; border.color: root.cLine
                                Column {
                                    anchors.fill: parent; anchors.margins: 8
                                    Text { text: root.tr(modelData.k); color: root.cFaint; font.pixelSize: 11 }
                                    Text { text: modelData.v; color: root.cText; font.pixelSize: 14; font.bold: true; elide: Text.ElideRight; width: parent.width }
                                }
                            }
                        }
                        Row {
                            spacing: 6
                            Button {
                                text: root.tr("listen"); onClicked: bridge.startListen()
                                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12 }
                                leftPadding: 10; rightPadding: 10; topPadding: 8; bottomPadding: 8
                            }
                            Button {
                                text: root.tr("interrupt"); onClicked: bridge.interrupt()
                                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12 }
                                leftPadding: 10; rightPadding: 10; topPadding: 8; bottomPadding: 8
                            }
                        }
                    }
                }
                Rectangle {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    color: root.dark ? "#0e1416" : "#d9e4e0"
                    ColumnLayout {
                        anchors.fill: parent; anchors.margins: 12; spacing: 10
                        Rectangle {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            radius: 12; color: root.dark ? "#0a1012" : "#cfdcd7"; border.color: root.cLine
                            Text {
                                anchors.centerIn: parent
                                horizontalAlignment: Text.AlignHCenter
                                text: "小栖\n" + root.tr("noVideo")
                                color: root.cMuted; font.pixelSize: 14
                            }
                        }
                        RowLayout {
                            Text {
                                Layout.fillWidth: true
                                text: root.mjpegUrl
                                color: root.cFaint
                                font.pixelSize: 11
                                elide: Text.ElideMiddle
                            }
                            Button {
                                text: root.tr("openVideo")
                                onClicked: bridge.setCameraEnabled(true)
                                background: Rectangle { radius: 8; color: root.cAccent }
                                contentItem: Text { text: parent.text; color: root.cAccentInk; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                            }
                            Button {
                                text: root.tr("closeVideo")
                                onClicked: bridge.setCameraEnabled(false)
                                background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                                contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                            }
                        }
                    }
                }
            }
        }

        // 动作
        Item {
            Rectangle {
                anchors.fill: parent
                anchors.margins: 14
                radius: 16
                color: root.cElev
                border.color: root.cLine
                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 12
                    RowLayout {
                        Text { text: root.tr("pageMotion"); color: root.cText; font.pixelSize: 22; font.bold: true }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: root.displayActions.length + " / " + root.actionList.length
                            color: root.cFaint
                            font.pixelSize: 12
                        }
                    }
                    Text { text: root.tr("motionHint"); color: root.cMuted; font.pixelSize: 13 }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        TextField {
                            Layout.preferredWidth: 240
                            placeholderText: root.tr("search")
                            onTextChanged: root.motionQuery = text
                            color: root.cText
                            background: Rectangle { radius: 10; color: root.cSoft; border.color: root.cLine }
                        }
                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            Repeater {
                                model: [
                                    { id: "all", k: "all" },
                                    { id: "basic", k: "basic" },
                                    { id: "show", k: "show" },
                                    { id: "arm", k: "arm" }
                                ]
                                delegate: Button {
                                    text: root.tr(modelData.k)
                                    onClicked: root.motionFilter = modelData.id
                                    background: Rectangle {
                                        radius: 14
                                        color: root.motionFilter === modelData.id ? root.cAccent : root.cSoft
                                        border.color: root.cLine
                                    }
                                    contentItem: Text {
                                        text: parent.text
                                        color: root.motionFilter === modelData.id ? root.cAccentInk : root.cMuted
                                        font.pixelSize: 12; font.bold: true
                                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                                    }
                                    leftPadding: 12; rightPadding: 12; topPadding: 6; bottomPadding: 6
                                }
                            }
                        }
                    }
                    Text {
                        visible: root.actionList.length === 0
                        text: root.lang === "zh" ? "未加载到动作表，请重新编译客户端" : "Action list missing — rebuild the client"
                        color: root.cDanger
                    }
                    Flickable {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        contentWidth: width
                        contentHeight: motionFlow.implicitHeight
                        clip: true
                        Flow {
                            id: motionFlow
                            width: parent.width
                            spacing: 10
                            Repeater {
                                model: root.displayActions
                                delegate: Button {
                                    width: Math.max(140, (motionFlow.width - 30) / 4)
                                    height: 72
                                    onClicked: {
                                        root.pendingActionId = modelData.id
                                        root.pendingActionLabel = modelData.label
                                        root.pendingDefaults = modelData.defaults
                                        actionDialog.open()
                                    }
                                    background: Rectangle {
                                        radius: 12
                                        color: root.cSoft
                                        border.color: parent.hovered ? root.cAccent : root.cLine
                                    }
                                    contentItem: Column {
                                        anchors.centerIn: parent
                                        spacing: 4
                                        Text {
                                            text: modelData.label
                                            color: root.cText
                                            font.bold: true
                                            font.pixelSize: 14
                                            anchors.horizontalCenter: parent.horizontalCenter
                                        }
                                        Text {
                                            text: modelData.id
                                            color: root.cFaint
                                            font.pixelSize: 10
                                            anchors.horizontalCenter: parent.horizontalCenter
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // 对话
        Item {
            RowLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 12

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 16
                    color: root.cElev
                    border.color: root.cLine
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10
                        Text { text: root.tr("pageChat"); color: root.cText; font.pixelSize: 22; font.bold: true }
                        Text { text: root.tr("chatHint"); color: root.cMuted; font.pixelSize: 13 }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            radius: 12
                            color: root.cSoft
                            border.color: root.cLine
                            ListView {
                                id: chatList
                                anchors.fill: parent
                                anchors.margins: 10
                                clip: true
                                spacing: 8
                                model: root.chatMessages
                                delegate: Item {
                                    width: chatList.width
                                    height: bubble.implicitHeight
                                    Rectangle {
                                        id: bubble
                                        anchors.right: modelData.role === "user" ? parent.right : undefined
                                        anchors.left: modelData.role === "user" ? undefined : parent.left
                                        width: Math.min(chatList.width * 0.78, Math.max(80, msgText.implicitWidth + 24))
                                        radius: 12
                                        color: modelData.role === "user" ? root.cAccent : root.cElev
                                        border.color: root.cLine
                                        implicitHeight: msgText.implicitHeight + 16
                                        Text {
                                            id: msgText
                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.verticalCenter: parent.verticalCenter
                                            anchors.margins: 10
                                            text: modelData.text
                                            wrapMode: Text.Wrap
                                            color: modelData.role === "user" ? root.cAccentInk : root.cText
                                            font.pixelSize: 13
                                        }
                                    }
                                }
                            }
                            Text {
                                anchors.centerIn: parent
                                visible: root.chatMessages.length === 0
                                text: root.lang === "zh" ? "发送一句话开始对话" : "Send a message to start"
                                color: root.cFaint
                            }
                        }

                        Flow {
                            Layout.fillWidth: true
                            spacing: 6
                            Repeater {
                                model: root.lang === "zh"
                                       ? ["你好小栖", "向前走两步", "挥挥手", "坐下", "复位"]
                                       : ["Hello Xiaoqi", "Walk forward", "Wave", "Sit down", "Home"]
                                delegate: Button {
                                    text: modelData
                                    onClicked: {
                                        root.pushChat("user", modelData)
                                        bridge.injectText(modelData, true)
                                    }
                                    background: Rectangle { radius: 14; color: root.cSoft; border.color: root.cLine }
                                    contentItem: Text { text: parent.text; color: root.cMuted; font.pixelSize: 12; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                    leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
                                }
                            }
                        }

                        RowLayout {
                            TextField {
                                id: chatField
                                Layout.fillWidth: true
                                placeholderText: root.tr("chatPh")
                                color: root.cText
                                background: Rectangle { radius: 10; color: root.cSoft; border.color: root.cLine }
                                Keys.onReturnPressed: sendBtn.clicked()
                            }
                            Button {
                                id: sendBtn
                                text: root.tr("send")
                                onClicked: {
                                    var text = chatField.text.trim()
                                    if (!text.length) return
                                    root.pushChat("user", text)
                                    bridge.injectText(text, true)
                                    chatField.text = ""
                                }
                                background: Rectangle { radius: 10; color: root.cAccent }
                                contentItem: Text { text: parent.text; color: root.cAccentInk; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                                leftPadding: 14; rightPadding: 14; topPadding: 8; bottomPadding: 8
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.preferredWidth: root.width >= 900 ? 220 : 0
                    Layout.fillHeight: true
                    visible: root.width >= 900
                    radius: 16
                    color: root.cElev
                    border.color: root.cLine
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10
                        Text { text: root.tr("pageLog"); color: root.cText; font.bold: true; font.pixelSize: 16 }
                        Repeater {
                            model: [
                                { k: "dialog", v: bridge.dialog },
                                { k: "emotion", v: bridge.emotion },
                                { k: "motion", v: bridge.motion },
                                { k: "link", v: bridge.connected ? root.tr("online") : root.tr("offline") }
                            ]
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                height: 58
                                radius: 12
                                color: root.cSoft
                                border.color: root.cLine
                                Column {
                                    anchors.fill: parent; anchors.margins: 10
                                    Text { text: root.tr(modelData.k); color: root.cFaint; font.pixelSize: 11 }
                                    Text { text: modelData.v; color: root.cText; font.pixelSize: 14; font.bold: true; elide: Text.ElideRight; width: parent.width }
                                }
                            }
                        }
                        Button {
                            Layout.fillWidth: true
                            text: root.tr("listen")
                            onClicked: bridge.startListen()
                            background: Rectangle { radius: 10; color: root.cSoft; border.color: root.cLine }
                            contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.bold: true }
                            topPadding: 10; bottomPadding: 10
                        }
                        Button {
                            Layout.fillWidth: true
                            text: root.tr("interrupt")
                            onClicked: bridge.interrupt()
                            background: Rectangle { radius: 10; color: root.cSoft; border.color: root.cLine }
                            contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.bold: true }
                            topPadding: 10; bottomPadding: 10
                        }
                        Item { Layout.fillHeight: true }
                    }
                }
            }
        }

        // 诊断
        Item {
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 12
                RowLayout {
                    Text { text: root.tr("pageLog"); color: root.cText; font.pixelSize: 22; font.bold: true }
                    Item { Layout.fillWidth: true }
                    Button {
                        text: root.lang === "zh" ? "清空日志" : "Clear"
                        onClicked: logModel.clear()
                        background: Rectangle { radius: 8; color: root.cSoft; border.color: root.cLine }
                        contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; font.pixelSize: 12 }
                        leftPadding: 10; rightPadding: 10; topPadding: 6; bottomPadding: 6
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: root.width >= 900 ? 5 : (root.width >= 600 ? 3 : 2)
                    rowSpacing: 8
                    columnSpacing: 8
                    Repeater {
                        model: [
                            { k: "link", v: bridge.connected ? root.tr("online") : root.tr("offline") },
                            { k: "dialog", v: bridge.dialog },
                            { k: "motion", v: bridge.motion },
                            { k: "emotion", v: bridge.emotion },
                            { k: "camera", v: bridge.camera }
                        ]
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 78
                            radius: 14
                            color: root.cElev
                            border.color: root.cLine
                            Column {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 6
                                Text { text: root.tr(modelData.k); color: root.cFaint; font.pixelSize: 11; font.bold: true }
                                Text { text: modelData.v; color: root.cText; font.pixelSize: 16; font.bold: true; elide: Text.ElideRight; width: parent.width }
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 16
                    color: root.dark ? "#0c1214" : "#12241f"
                    border.color: root.cLine
                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 8
                        Text {
                            text: root.lang === "zh" ? "联调日志" : "Debug console"
                            color: "#9eb8b0"
                            font.pixelSize: 12
                            font.bold: true
                        }
                        ListView {
                            id: logView
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            clip: true
                            model: ListModel { id: logModel }
                            delegate: Rectangle {
                                width: logView.width
                                height: logLine.implicitHeight + 10
                                color: index % 2 ? "#00000020" : "transparent"
                                Text {
                                    id: logLine
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.margins: 6
                                    text: line
                                    color: "#d7e4df"
                                    font.family: "Consolas"
                                    font.pixelSize: 11
                                    wrapMode: Text.WrapAnywhere
                                }
                            }
                        }
                        Text {
                            visible: logModel.count === 0
                            Layout.alignment: Qt.AlignHCenter
                            text: root.lang === "zh" ? "连接后这里会显示收发消息" : "Messages appear here after connect"
                            color: "#6f857e"
                        }
                    }
                    Connections {
                        target: bridge
                        function onLogLine(line) {
                            logModel.insert(0, { line: line })
                            if (logModel.count > 250) logModel.remove(logModel.count - 1)
                        }
                    }
                }
            }
        }
    }

    footer: Rectangle {
        visible: root.width < 720
        height: visible ? 56 : 0
        color: root.cElev
        RowLayout {
            anchors.fill: parent
            Repeater {
                model: [
                    { t: "pageControl", i: 0 },
                    { t: "pageMotion", i: 1 },
                    { t: "pageChat", i: 2 },
                    { t: "pageLog", i: 3 }
                ]
                delegate: Button {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    text: root.tr(modelData.t)
                    onClicked: root.viewIndex = modelData.i
                    background: Rectangle { color: root.viewIndex === modelData.i ? root.cSoft : "transparent" }
                    contentItem: Text {
                        text: parent.text
                        color: root.viewIndex === modelData.i ? root.cAccent : root.cMuted
                        font.bold: true; font.pixelSize: 12
                        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    }
                }
            }
        }
    }

    Dialog {
        id: connectDialog
        title: root.tr("connectTitle")
        modal: true
        anchors.centerIn: parent
        width: Math.min(440, root.width - 24)
        background: Rectangle { color: root.cElev; border.color: root.cLine; radius: 14 }
        ColumnLayout {
            width: parent.width
            Text { text: root.tr("connectHint"); color: root.cMuted; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Label {
                text: root.tr("boardIp")
                color: root.cFaint
                font.pixelSize: 12
                font.bold: true
            }
            TextField {
                id: ipField
                text: root.boardIp
                placeholderText: root.tr("boardIpPh")
                color: root.cText
                background: Rectangle { radius: 8; color: root.cSoft; border.color: root.cLine }
                Layout.fillWidth: true
                onTextChanged: root.applyHost(text)
                Keys.onReturnPressed: connectBtn.clicked()
            }
            Text {
                text: root.tr("autoEndpoints") + "：ws://" + root.boardIp + ":9090 · http://" + root.boardIp + ":8081"
                color: root.cFaint
                font.pixelSize: 11
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            RowLayout {
                Button {
                    text: root.tr("disconnect")
                    onClicked: { bridge.disconnectFromHost(); connectDialog.close() }
                    background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                    contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Item { Layout.fillWidth: true }
                Button {
                    id: connectBtn
                    text: root.tr("connectGo")
                    onClicked: {
                        root.applyHost(ipField.text)
                        bridge.connectToUrl(root.wsUrl)
                        root.viewIndex = 0
                        connectDialog.close()
                    }
                    background: Rectangle { radius: 8; color: root.cAccent }
                    contentItem: Text { text: parent.text; color: root.cAccentInk; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                }
            }
        }
    }

    Dialog {
        id: estopDialog
        title: root.tr("estopTitle")
        modal: true
        anchors.centerIn: parent
        width: Math.min(440, root.width - 24)
        background: Rectangle { color: root.cElev; border.color: root.cLine; radius: 14 }
        ColumnLayout {
            width: parent.width
            Text { text: root.tr("estopHint"); color: root.cMuted; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Slider {
                id: estopSlider
                from: 0; to: 100; value: 0
                Layout.fillWidth: true
                onMoved: if (value >= 98) { bridge.callStop(); value = 0; estopDialog.close() }
            }
            RowLayout {
                Item { Layout.fillWidth: true }
                Button {
                    text: root.tr("cancel")
                    onClicked: { estopSlider.value = 0; estopDialog.close() }
                    background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                    contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Button {
                    text: root.tr("estopNow")
                    onClicked: { bridge.callStop(); estopSlider.value = 0; estopDialog.close() }
                    background: Rectangle { radius: 8; color: root.cDanger }
                    contentItem: Text { text: parent.text; color: "white"; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                }
            }
        }
    }

    Dialog {
        id: actionDialog
        title: root.tr("actionTitle")
        modal: true
        anchors.centerIn: parent
        width: Math.min(440, root.width - 24)
        background: Rectangle { color: root.cElev; border.color: root.cLine; radius: 14 }
        ColumnLayout {
            width: parent.width
            Text { text: root.pendingActionLabel; color: root.cText; font.bold: true; font.pixelSize: 16 }
            Text { text: "ID: " + root.pendingActionId; color: root.cMuted }
            RowLayout {
                Item { Layout.fillWidth: true }
                Button {
                    text: root.tr("cancel"); onClicked: actionDialog.close()
                    background: Rectangle { radius: 8; color: "transparent"; border.color: root.cLine }
                    contentItem: Text { text: parent.text; color: root.cText; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                }
                Button {
                    text: root.tr("run")
                    onClicked: {
                        var d = root.pendingDefaults
                        bridge.sendPerformMotion(root.pendingActionId, d.steps || 3, d.speed || 700, d.direction || 1, d.amount || 30, d.arm_swing || 50)
                        actionDialog.close()
                    }
                    background: Rectangle { radius: 8; color: root.cAccent }
                    contentItem: Text { text: parent.text; color: root.cAccentInk; font.bold: true; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
                    leftPadding: 12; rightPadding: 12; topPadding: 8; bottomPadding: 8
                }
            }
        }
    }
}
