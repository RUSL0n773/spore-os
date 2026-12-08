#include <QApplication>
#include <QMainWindow>
#include <QTabBar>
#include <QStackedWidget>
#include <QToolButton>
#include <QShortcut>
#include <QKeySequence>
#include <QFont>
#include <QFontDatabase>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QByteArray>
#include <QCoreApplication>
#include <QDebug>
#include <QVBoxLayout>
#include <QHBoxLayout>
#include <QFrame>
#include <QLabel>
#include <QPushButton>
#include <QSizePolicy>
#include <QProcessEnvironment>
#include <QTimer>
#include <QColor>
#include <QPalette>
#include <QEvent>
#include <QKeyEvent>
#include <QCloseEvent>
#include <QFileSystemWatcher>
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonValue>
#include <QStandardPaths>
#include <QSaveFile>
#include <QImage>
#include <QPainter>
#include <QSvgRenderer>

#include <qtermwidget.h>

// ==========================================
// SPOR THEME & TERMINAL COLORS
// ==========================================

struct SporeThemeData
{
    bool valid = false;
    int revision = -1;
    QColor accent;
    QColor bg;
    QColor surface;
    QColor panel;
    QColor text;
    QColor textDim;
    QColor border;
};

struct TerminalThemeColors
{
    bool isDark = true;
    QColor windowBg;
    QColor surfaceBg;
    QColor panelBg;
    QColor borderColor;
    QColor tabBarBg;
    QColor tabHoverBg;
    QColor accentColor;
    QColor mutedColor;
    QColor hoverTextColor;
    QColor scrollbarBg;
    QColor scrollbarHandle;
};

static QString sporeThemeFilePath()
{
    return QStandardPaths::writableLocation(QStandardPaths::ConfigLocation)
           + "/spore/theme.json";
}

static QString sporePromptFilePath()
{
    return QDir::temp().filePath(
        QString("spor-terminal-ps1-%1.sh").arg(QCoreApplication::applicationPid())
    );
}

static QString sporeBgImagePath(int generation)
{
    return QDir::temp().filePath(
        QString("spor-terminal-bg-%1-%2.png")
            .arg(QCoreApplication::applicationPid())
            .arg(generation)
    );
}

static QFont resolveTerminalFont()
{
    const QStringList candidates = {
        "Iosevka",
        "Iosevka Term",
        "Iosevka Nerd Font",
        "Iosevka Nerd Font Mono",
        "Monospace"
    };

    const QStringList available = QFontDatabase::families();
    QString chosen = QStringLiteral("Monospace");

    for (const QString &candidate : candidates)
    {
        for (const QString &family : available)
        {
            if (family.compare(candidate, Qt::CaseInsensitive) == 0)
            {
                chosen = family;
                break;
            }
        }
        if (chosen.compare("Monospace", Qt::CaseInsensitive) != 0)
            break;
    }

    QFont font(chosen, 12);
    font.setStyleHint(QFont::Monospace);
    font.setFixedPitch(true);
    return font;
}

static QColor parseJsonColor(const QJsonObject &obj, const QString &key)
{
    const QString hex = obj.value(key).toString().trimmed();
    QColor c(hex);
    return c.isValid() ? c : QColor();
}

static SporeThemeData readSporeThemeFile()
{
    SporeThemeData data;
    QFile file(sporeThemeFilePath());
    if (!file.open(QIODevice::ReadOnly | QIODevice::Text))
        return data;

    const QJsonDocument doc = QJsonDocument::fromJson(file.readAll());
    if (!doc.isObject())
        return data;

    const QJsonObject root = doc.object();
    const QJsonValue revVal = root.value("revision");
    if (revVal.isDouble())
    {
        data.revision = revVal.toInt(-1);
    }

    data.accent = parseJsonColor(root, "accent");

    const QJsonObject colors = root.value("colors").toObject();
    if (!colors.isEmpty())
    {
        data.bg = parseJsonColor(colors, "bg");
        data.surface = parseJsonColor(colors, "surface");
        data.panel = parseJsonColor(colors, "panel");
        data.text = parseJsonColor(colors, "text");
        data.textDim = parseJsonColor(colors, "text_dim");
        data.border = parseJsonColor(colors, "border");
    }

    if (data.accent.isValid() || data.bg.isValid() || data.surface.isValid())
    {
        data.valid = true;
    }

    return data;
}

static QString buildPromptWithColor(const QColor &accent)
{
    return QString("\\u@\\h\\n\\[\\e[38;2;%1;%2;%3m\\]❯\\[\\e[0m\\] ")
        .arg(accent.red())
        .arg(accent.green())
        .arg(accent.blue());
}

static bool writePromptFile(const QColor &accent)
{
    QSaveFile out(sporePromptFilePath());
    if (!out.open(QIODevice::WriteOnly | QIODevice::Text))
        return false;

    const QString ps1 = buildPromptWithColor(accent);
    QString escaped = ps1;
    escaped.replace("'", "'\\''");

    const QByteArray content = QString("PS1='%1'\n").arg(escaped).toUtf8();
    if (out.write(content) != content.size())
    {
        out.cancelWriting();
        return false;
    }

    return out.commit();
}

static QString renderTintedLogoPng(
    const QString &svgPath,
    const QColor &accent,
    int generation,
    const QString &previousGeneratedPath
)
{
    if (svgPath.isEmpty() || !accent.isValid())
        return svgPath;

    QSvgRenderer renderer(svgPath);
    if (!renderer.isValid())
        return svgPath;

    QSize size = renderer.defaultSize();
    if (!size.isValid() || size.isEmpty())
        size = QSize(800, 600);

    QImage img(size, QImage::Format_ARGB32_Premultiplied);
    img.fill(Qt::transparent);

    {
        QPainter painter(&img);
        painter.setRenderHint(QPainter::Antialiasing, true);
        renderer.render(&painter);

        painter.setCompositionMode(QPainter::CompositionMode_SourceIn);
        painter.fillRect(img.rect(), accent);
    }

    const QString outPath = sporeBgImagePath(generation);
    if (!img.save(outPath, "PNG"))
        return svgPath;

    if (!previousGeneratedPath.isEmpty()
        && previousGeneratedPath != outPath
        && previousGeneratedPath != svgPath)
    {
        QFile::remove(previousGeneratedPath);
    }

    return outPath;
}

static TerminalThemeColors buildThemeFromPalette(
    const QPalette &pal,
    const SporeThemeData &spore = SporeThemeData()
)
{
    TerminalThemeColors c;

    QColor win = spore.bg.isValid() ? spore.bg : pal.color(QPalette::Window);
    QColor base = spore.surface.isValid() ? spore.surface : pal.color(QPalette::Base);
    QColor altBase = spore.panel.isValid() ? spore.panel : pal.color(QPalette::AlternateBase);
    QColor winText = spore.text.isValid() ? spore.text : pal.color(QPalette::WindowText);
    QColor highlight = pal.color(QPalette::Highlight);

    c.isDark = (win.lightness() < 128);
    c.windowBg = win.isValid() ? win : QColor(c.isDark ? "#17191F" : "#F3F4F6");

    if (c.isDark)
    {
        c.surfaceBg = base.isValid() ? base : c.windowBg.lighter(115);
        c.panelBg = altBase.isValid() ? altBase : c.windowBg.lighter(125);
        c.borderColor = spore.border.isValid() ? spore.border : c.panelBg.lighter(130);

        c.tabBarBg = spore.surface.isValid()
                         ? spore.surface
                         : (altBase.isValid() && altBase != c.windowBg
                                ? altBase.darker(125)
                                : c.windowBg.darker(145));
        c.tabHoverBg = spore.panel.isValid()
                           ? spore.panel
                           : (base.isValid() ? base.lighter(115) : c.windowBg.lighter(112));

        if (spore.accent.isValid())
        {
            c.accentColor = spore.accent;
        }
        else if (highlight.isValid() && highlight.lightness() > 85)
        {
            c.accentColor = highlight;
        }
        else
        {
            c.accentColor = QColor("#B7F000");
        }

        c.mutedColor = spore.textDim.isValid()
                           ? spore.textDim
                           : (pal.color(QPalette::PlaceholderText).isValid()
                                  ? pal.color(QPalette::PlaceholderText)
                                  : QColor("#858B98"));
        c.hoverTextColor = winText.isValid() ? winText : QColor("#E5E7EB");
        c.scrollbarBg = c.tabBarBg;
        c.scrollbarHandle = c.panelBg.lighter(125);
    }
    else
    {
        c.surfaceBg = base.isValid() ? base : c.windowBg.darker(104);
        c.panelBg = altBase.isValid() ? altBase : c.windowBg.darker(108);
        c.borderColor = spore.border.isValid() ? spore.border : c.panelBg.darker(118);

        c.tabBarBg = spore.surface.isValid()
                         ? spore.surface
                         : (altBase.isValid() ? altBase.darker(106) : c.windowBg.darker(108));
        c.tabHoverBg = spore.panel.isValid()
                           ? spore.panel
                           : (base.isValid() ? base.darker(104) : c.windowBg.darker(105));

        if (spore.accent.isValid())
        {
            c.accentColor = spore.accent;
        }
        else if (highlight.isValid() && highlight.lightness() < 185)
        {
            c.accentColor = highlight;
        }
        else
        {
            c.accentColor = pal.color(QPalette::Link).isValid()
                                ? pal.color(QPalette::Link)
                                : QColor("#2563EB");
        }

        c.mutedColor = spore.textDim.isValid()
                           ? spore.textDim
                           : (pal.color(QPalette::PlaceholderText).isValid()
                                  ? pal.color(QPalette::PlaceholderText)
                                  : QColor("#6B7280"));
        c.hoverTextColor = winText.isValid() ? winText : QColor("#111827");
        c.scrollbarBg = c.tabBarBg;
        c.scrollbarHandle = c.panelBg.darker(120);
    }

    return c;
}

static bool isNanoRunningForShell(qint64 shellPid)
{
    if (shellPid <= 0)
        return false;

    QFile statFile(QString("/proc/%1/stat").arg(shellPid));
    if (!statFile.open(QIODevice::ReadOnly))
        return false;

    QByteArray statData = statFile.readAll();
    int rparen = statData.lastIndexOf(')');
    if (rparen < 0)
        return false;

    QList<QByteArray> fields = statData.mid(rparen + 2).split(' ');
    long long fgPgid = (fields.size() >= 6) ? fields[5].toLongLong() : -1;

    QDir procDir("/proc");
    const QStringList entries = procDir.entryList(QDir::Dirs | QDir::NoDotAndDotDot);

    for (const QString &entry : entries)
    {
        bool ok = false;
        qint64 pid = entry.toLongLong(&ok);
        if (!ok || pid <= 0)
            continue;

        QFile pStat(QString("/proc/%1/stat").arg(pid));
        if (!pStat.open(QIODevice::ReadOnly))
            continue;

        QByteArray pData = pStat.readAll();
        int pRparen = pData.lastIndexOf(')');
        int lparen = pData.indexOf('(');
        if (lparen < 0 || pRparen <= lparen)
            continue;

        QString comm = QString::fromLocal8Bit(pData.mid(lparen + 1, pRparen - lparen - 1));
        QList<QByteArray> pFields = pData.mid(pRparen + 2).split(' ');
        qint64 ppid = (pFields.size() >= 2) ? pFields[1].toLongLong() : -1;
        long long pgrp = (pFields.size() >= 3) ? pFields[2].toLongLong() : -1;

        bool matchesGroup = (fgPgid > 0 && pgrp == fgPgid);
        bool matchesParent = (ppid == shellPid);

        if ((matchesGroup || matchesParent) && comm.compare("nano", Qt::CaseInsensitive) == 0)
        {
            return true;
        }
    }

    return false;
}

static bool isNanoTitleModified(const QString &rawTitle)
{
    const QString lower = rawTitle.toLower();
    return lower.contains("modified")
           || lower.contains("изменён")
           || lower.contains("изменено")
           || rawTitle.contains('*');
}

// ==========================================
// CUSTOM TAB BAR & HEADER
// ==========================================

class SporTabBar : public QTabBar
{
public:
    explicit SporTabBar(QWidget *parent = nullptr)
        : QTabBar(parent)
    {
        setExpanding(false);
        setUsesScrollButtons(true);
        setElideMode(Qt::ElideRight);
        setDrawBase(false);
    }
};

class SporTabHeader : public QWidget
{
public:
    SporTabBar *tabBar = nullptr;
    QToolButton *addButton = nullptr;

    explicit SporTabHeader(QWidget *parent = nullptr)
        : QWidget(parent)
    {
        setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Fixed);
        setFixedHeight(30);

        auto *layout = new QHBoxLayout(this);
        layout->setContentsMargins(0, 0, 6, 0);
        layout->setSpacing(4);

        tabBar = new SporTabBar(this);
        tabBar->setSizePolicy(QSizePolicy::Preferred, QSizePolicy::Fixed);
        tabBar->setFixedHeight(30);

        addButton = new QToolButton(this);
        addButton->setText("+");
        addButton->setToolTip("Новый терминал (Ctrl+T)");
        addButton->setCursor(Qt::PointingHandCursor);
        addButton->setAutoRaise(true);
        addButton->setFixedSize(26, 26);
        addButton->setFocusPolicy(Qt::NoFocus);

        layout->addWidget(tabBar);
        layout->addWidget(addButton);
        layout->addStretch(1);

        applyTheme(buildThemeFromPalette(QApplication::palette()));
    }

    void applyTheme(const TerminalThemeColors &theme)
    {
        setStyleSheet(QString("background: %1;").arg(theme.tabBarBg.name()));

        addButton->setStyleSheet(QString(R"(
            QToolButton {
                color: %1;
                background: transparent;
                border: none;
                border-radius: 5px;
                font-size: 18px;
                font-weight: 500;
                padding: 0px;
            }
            QToolButton:hover {
                color: %2;
                background: %3;
            }
            QToolButton:pressed {
                background: %4;
            }
        )")
            .arg(theme.mutedColor.name())
            .arg(theme.accentColor.name())
            .arg(theme.tabHoverBg.name())
            .arg(theme.windowBg.name()));
    }
};

// ==========================================
// IN-APP NANO GUARD MODAL
// ==========================================

class NanoGuardOverlay : public QWidget
{
public:
    QPushButton *returnButton = nullptr;
    QPushButton *forceCloseButton = nullptr;

    explicit NanoGuardOverlay(QWidget *parent = nullptr)
        : QWidget(parent)
    {
        hide();
        setAttribute(Qt::WA_StyledBackground, true);

        auto *outerLayout = new QVBoxLayout(this);
        outerLayout->setAlignment(Qt::AlignCenter);

        card = new QFrame(this);
        card->setObjectName("nanoGuardCard");
        card->setFixedWidth(420);

        auto *cardLayout = new QVBoxLayout(card);
        cardLayout->setContentsMargins(20, 18, 20, 18);
        cardLayout->setSpacing(12);

        titleLabel = new QLabel("Файл в nano не сохранён", card);

        messageLabel = new QLabel(
            "В этом терминале открыт изменённый файл в nano (~).\n"
            "Вернуться в терминал и сохранить его перед закрытием?",
            card
        );
        messageLabel->setWordWrap(true);

        auto *buttonsLayout = new QHBoxLayout();
        buttonsLayout->setSpacing(10);
        buttonsLayout->addStretch(1);

        forceCloseButton = new QPushButton("Всё равно закрыть", card);
        forceCloseButton->setCursor(Qt::PointingHandCursor);

        returnButton = new QPushButton("Вернуться в терминал", card);
        returnButton->setCursor(Qt::PointingHandCursor);

        buttonsLayout->addWidget(forceCloseButton);
        buttonsLayout->addWidget(returnButton);

        cardLayout->addWidget(titleLabel);
        cardLayout->addWidget(messageLabel);
        cardLayout->addLayout(buttonsLayout);

        outerLayout->addWidget(card);

        applyTheme(buildThemeFromPalette(QApplication::palette()));
    }

    void applyTheme(const TerminalThemeColors &theme)
    {
        QColor backdrop = theme.windowBg;
        backdrop.setAlpha(185);
        setStyleSheet(QString("background: rgba(%1, %2, %3, %4);")
                          .arg(backdrop.red())
                          .arg(backdrop.green())
                          .arg(backdrop.blue())
                          .arg(backdrop.alpha()));

        card->setStyleSheet(QString(R"(
            QFrame#nanoGuardCard {
                background: %1;
                border: 1px solid %2;
                border-radius: 8px;
            }
        )")
            .arg(theme.panelBg.name())
            .arg(theme.borderColor.name()));

        titleLabel->setStyleSheet(QString(R"(
            color: %1;
            font-size: 15px;
            font-weight: 600;
            background: transparent;
        )").arg(theme.hoverTextColor.name()));

        messageLabel->setStyleSheet(QString(R"(
            color: %1;
            font-size: 13px;
            background: transparent;
        )").arg(theme.mutedColor.name()));

        forceCloseButton->setStyleSheet(QString(R"(
            QPushButton {
                color: %1;
                background: %2;
                border: 1px solid %3;
                border-radius: 5px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background: %4;
                color: %5;
            }
        )")
            .arg(theme.mutedColor.name())
            .arg(theme.surfaceBg.name())
            .arg(theme.borderColor.name())
            .arg(theme.tabHoverBg.name())
            .arg(theme.hoverTextColor.name()));

        const QString primaryTextColor =
            (theme.accentColor.lightness() > 140) ? "#101418" : "#F3F4F6";

        returnButton->setStyleSheet(QString(R"(
            QPushButton {
                color: %1;
                background: %2;
                border: none;
                border-radius: 5px;
                padding: 6px 14px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton:hover {
                background: %3;
            }
        )")
            .arg(primaryTextColor)
            .arg(theme.accentColor.name())
            .arg(theme.accentColor.lighter(112).name()));
    }

private:
    QFrame *card = nullptr;
    QLabel *titleLabel = nullptr;
    QLabel *messageLabel = nullptr;
};

// ==========================================
// TERMINAL PAGE
// ==========================================

class TerminalPage : public QWidget
{
public:
    QTermWidget *terminal = nullptr;
    int tabNumber = 1;
    bool isNanoActive = false;
    bool hasUnsavedNano = false;
    bool awaitingSaveConfirm = false;

    explicit TerminalPage(
        int number,
        const QString &logoPath,
        const QString &ps1FilePath,
        const TerminalThemeColors &theme,
        QWidget *parent = nullptr
    ) : QWidget(parent),
        tabNumber(number)
    {
        auto *layout = new QVBoxLayout(this);
        layout->setContentsMargins(0, 0, 0, 0);
        layout->setSpacing(0);

        terminal = new QTermWidget(0, this);
        terminal->setTerminalFont(resolveTerminalFont());

        terminal->setColorScheme("Linux");
        terminal->setScrollBarPosition(QTermWidget::ScrollBarRight);
        terminal->setHistorySize(10000);
        terminal->setWorkingDirectory(QDir::homePath());

        terminal->setShellProgram("/bin/bash");
        terminal->setArgs(QStringList{"--norc", "-i"});

        QProcessEnvironment environment = QProcessEnvironment::systemEnvironment();
        environment.insert("TERM", "xterm-256color");
        environment.insert("COLORTERM", "truecolor");
        environment.insert("PS1", buildPromptWithColor(theme.accentColor));
        environment.insert("SPORE_PS1_FILE", ps1FilePath);
        environment.insert(
            "PROMPT_COMMAND",
            QString("[ -r \"%1\" ] && . \"%1\"").arg(ps1FilePath)
        );
        environment.insert(
            "LS_COLORS",
            "di=1;34:ln=1;36:ex=1;32:*.tar=1;31:*.zip=1;31:*.gz=1;31:*.jpg=1;35:*.png=1;35"
        );
        terminal->setEnvironment(environment.toStringList());

        applyBackgroundImage(logoPath);
        applyTheme(theme);
        layout->addWidget(terminal);

        auto *copyShortcut = new QShortcut(QKeySequence("Ctrl+Shift+C"), this);
        copyShortcut->setContext(Qt::WidgetWithChildrenShortcut);
        connect(copyShortcut, &QShortcut::activated, terminal, &QTermWidget::copyClipboard);

        auto *pasteShortcut = new QShortcut(QKeySequence("Ctrl+Shift+V"), this);
        pasteShortcut->setContext(Qt::WidgetWithChildrenShortcut);
        connect(pasteShortcut, &QShortcut::activated, this, [this]() {
            if (terminal)
            {
                terminal->pasteClipboard();
                if (isNanoActive)
                {
                    hasUnsavedNano = true;
                    awaitingSaveConfirm = false;
                }
            }
        });

        terminal->startShellProgram();
        terminal->setFocus();
    }

    QString defaultTabTitle() const
    {
        return QString("Terminal %1").arg(tabNumber);
    }

    void handleNanoKeyInput(QKeyEvent *keyEvent)
    {
        if (!isNanoActive || !keyEvent)
            return;

        const int key = keyEvent->key();
        const quint32 scan = keyEvent->nativeScanCode();
        const Qt::KeyboardModifiers mods = keyEvent->modifiers();

        // Игнорируем клавиши-модификаторы и навигацию
        if (key == Qt::Key_Shift || key == Qt::Key_Control || key == Qt::Key_Alt
            || key == Qt::Key_Meta || key == Qt::Key_Up || key == Qt::Key_Down
            || key == Qt::Key_Left || key == Qt::Key_Right || key == Qt::Key_Home
            || key == Qt::Key_End || key == Qt::Key_PageUp || key == Qt::Key_PageDown
            || key == Qt::Key_Escape)
        {
            return;
        }

        // Ctrl+S (скан-код 39) — мгновенное сохранение в nano
        if ((mods & Qt::ControlModifier) && (key == Qt::Key_S || scan == 39))
        {
            awaitingSaveConfirm = false;
            hasUnsavedNano = false;
            return;
        }

        // Ctrl+O (скан-код 32) — запрос имени файла для сохранения
        if ((mods & Qt::ControlModifier) && (key == Qt::Key_O || scan == 32))
        {
            awaitingSaveConfirm = true;
            return;
        }

        // Подтверждение имени файла по Enter после Ctrl+O сбрасывает флаг несохранённых правок
        if (awaitingSaveConfirm && (key == Qt::Key_Return || key == Qt::Key_Enter))
        {
            awaitingSaveConfirm = false;
            hasUnsavedNano = false;
            return;
        }

        // Ctrl+C (скан-код 54) отменяет запрос сохранения
        if ((mods & Qt::ControlModifier) && (key == Qt::Key_C || scan == 54))
        {
            awaitingSaveConfirm = false;
            return;
        }

        // Остальные Ctrl-команды nano (кроме Ctrl+K [45] и Ctrl+U [30]) буфер не меняют
        if (mods & Qt::ControlModifier)
        {
            if (key == Qt::Key_K || key == Qt::Key_U || scan == 45 || scan == 30)
            {
                hasUnsavedNano = true;
                awaitingSaveConfirm = false;
            }
            return;
        }

        // Если вводим имя файла при сохранении, не помечаем буфер снова грязным
        if (awaitingSaveConfirm)
            return;

        // Любой ввод текста, Enter, Tab, Backspace, Delete меняет буфер в nano
        if (!keyEvent->text().isEmpty()
            || key == Qt::Key_Backspace
            || key == Qt::Key_Delete
            || key == Qt::Key_Return
            || key == Qt::Key_Enter
            || key == Qt::Key_Tab)
        {
            hasUnsavedNano = true;
        }
    }

    void applyBackgroundImage(const QString &logoPath)
    {
        if (!terminal || logoPath.isEmpty())
            return;

        terminal->setTerminalBackgroundImage(logoPath);
        terminal->setTerminalBackgroundMode(4);
        terminal->update();
    }

    void applyTheme(const TerminalThemeColors &theme)
    {
        if (!terminal)
            return;

        terminal->setStyleSheet(QString(R"(
            QScrollBar:vertical {
                background: %1;
                width: 10px;
                margin: 0px;
                border: none;
            }
            QScrollBar::handle:vertical {
                background: %2;
                min-height: 24px;
                border-radius: 5px;
            }
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
            }
        )").arg(theme.scrollbarBg.name(), theme.scrollbarHandle.name()));
    }
};

// ==========================================
// MAIN WINDOW
// ==========================================

class SporTerminal : public QMainWindow
{
public:
    SporTerminal()
    {
        setWindowTitle("СПОР Terminal");
        resize(1050, 680);

        auto *central = new QWidget(this);
        auto *mainLayout = new QVBoxLayout(central);
        mainLayout->setContentsMargins(0, 0, 0, 0);
        mainLayout->setSpacing(0);

        tabHeader = new SporTabHeader(central);
        tabs = tabHeader->tabBar;
        tabs->setMovable(true);

        stack = new QStackedWidget(central);
        stack->setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Expanding);

        mainLayout->addWidget(tabHeader);
        mainLayout->addWidget(stack);
        setCentralWidget(central);

        guardOverlay = new NanoGuardOverlay(central);
        guardOverlay->setGeometry(central->rect());

        ps1FilePath = sporePromptFilePath();
        sourceSvgLogoPath = findLogo();
        setupThemeWatcher();
        syncThemeState(true);

        qApp->installEventFilter(this);

        connect(
            guardOverlay->returnButton,
            &QPushButton::clicked,
            this,
            [this]() { dismissNanoGuard(true); }
        );

        connect(
            guardOverlay->forceCloseButton,
            &QPushButton::clicked,
            this,
            [this]() { dismissNanoGuard(false); }
        );

        connect(
            tabHeader->addButton,
            &QToolButton::clicked,
            this,
            [this]() { createTab(); }
        );

        connect(
            tabs,
            &QTabBar::currentChanged,
            this,
            [this](int index)
            {
                if (index >= 0 && index < stack->count())
                {
                    stack->setCurrentIndex(index);
                    if (auto *page = dynamic_cast<TerminalPage *>(stack->widget(index)))
                    {
                        if (page->terminal && !guardOverlay->isVisible())
                            page->terminal->setFocus();
                    }
                }
            }
        );

        connect(
            tabs,
            &QTabBar::tabMoved,
            this,
            [this](int from, int to)
            {
                if (from < 0 || to < 0 || from >= stack->count() || to >= stack->count())
                    return;

                QWidget *w = stack->widget(from);
                stack->removeWidget(w);
                stack->insertWidget(to, w);
                stack->setCurrentIndex(tabs->currentIndex());
            }
        );

        auto *processPollTimer = new QTimer(this);
        processPollTimer->setInterval(200);
        connect(
            processPollTimer,
            &QTimer::timeout,
            this,
            [this]()
            {
                for (int i = 0; i < tabs->count(); ++i)
                {
                    auto *page = dynamic_cast<TerminalPage *>(stack->widget(i));
                    if (!page || !page->terminal)
                        continue;

                    bool nanoNow = isNanoRunningForShell(page->terminal->getShellPID());
                    QString title = nanoNow ? QStringLiteral("nano") : page->terminal->title();
                    refreshTabTitleAndColor(i, page, title, nanoNow);
                }
            }
        );
        processPollTimer->start();

        createTab();
        createShortcuts();
    }

    ~SporTerminal() override
    {
        if (!ps1FilePath.isEmpty())
        {
            QFile::remove(ps1FilePath);
        }
        if (!activeLogoPath.isEmpty() && activeLogoPath != sourceSvgLogoPath)
        {
            QFile::remove(activeLogoPath);
        }
    }

protected:
    void resizeEvent(QResizeEvent *event) override
    {
        QMainWindow::resizeEvent(event);
        if (centralWidget() && guardOverlay)
        {
            guardOverlay->setGeometry(centralWidget()->rect());
            if (guardOverlay->isVisible())
            {
                guardOverlay->raise();
            }
        }
    }

    void closeEvent(QCloseEvent *event) override
    {
        if (forceClosingWindow)
        {
            event->accept();
            return;
        }

        int dirtyIdx = findUnsavedNanoTabIndex();
        if (dirtyIdx >= 0)
        {
            event->ignore();
            openNanoGuard(dirtyIdx, -1);
            return;
        }

        event->accept();
    }

    bool eventFilter(QObject *watched, QEvent *event) override
    {
        if (watched == qApp && event->type() == QEvent::ApplicationPaletteChange)
        {
            syncThemeState(true);
        }
        else if (event->type() == QEvent::KeyPress)
        {
            auto *keyEvent = static_cast<QKeyEvent *>(event);
            QWidget *w = qobject_cast<QWidget *>(watched);
            while (w)
            {
                if (auto *page = dynamic_cast<TerminalPage *>(w))
                {
                    page->handleNanoKeyInput(keyEvent);
                    int idx = stack->indexOf(page);
                    if (idx >= 0)
                    {
                        refreshTabTitleAndColor(
                            idx,
                            page,
                            page->isNanoActive ? QStringLiteral("nano") : page->terminal->title(),
                            page->isNanoActive
                        );
                    }
                    break;
                }
                w = w->parentWidget();
            }
        }
        return QMainWindow::eventFilter(watched, event);
    }

private:
    enum class PendingAction
    {
        None,
        CloseTab,
        CloseWindow
    };

    SporTabHeader *tabHeader = nullptr;
    SporTabBar *tabs = nullptr;
    QStackedWidget *stack = nullptr;
    NanoGuardOverlay *guardOverlay = nullptr;
    QFileSystemWatcher *themeWatcher = nullptr;
    QString ps1FilePath;
    QString sourceSvgLogoPath;
    QString activeLogoPath;
    int nextTabNumber = 1;
    int lastRevision = -1;
    int bgGeneration = 0;
    int pendingTabIndex = -1;
    PendingAction pendingAction = PendingAction::None;
    bool forceClosingWindow = false;
    QString lastThemeFingerprint;
    TerminalThemeColors currentTheme;

    int findUnsavedNanoTabIndex() const
    {
        for (int i = 0; i < stack->count(); ++i)
        {
            auto *page = dynamic_cast<TerminalPage *>(stack->widget(i));
            if (page && page->isNanoActive && page->hasUnsavedNano)
            {
                return i;
            }
        }
        return -1;
    }

    void openNanoGuard(int dirtyTabIndex, int targetTabToClose)
    {
        if (dirtyTabIndex < 0 || dirtyTabIndex >= tabs->count())
            return;

        pendingTabIndex = targetTabToClose;
        pendingAction = (targetTabToClose >= 0)
                            ? PendingAction::CloseTab
                            : PendingAction::CloseWindow;

        tabs->setCurrentIndex(dirtyTabIndex);
        if (dirtyTabIndex < stack->count())
        {
            stack->setCurrentIndex(dirtyTabIndex);
        }

        if (centralWidget() && guardOverlay)
        {
            guardOverlay->setGeometry(centralWidget()->rect());
            guardOverlay->raise();
            guardOverlay->show();
        }
    }

    void dismissNanoGuard(bool returnToTerminal)
    {
        const PendingAction action = pendingAction;
        const int tabToClose = pendingTabIndex;

        pendingAction = PendingAction::None;
        pendingTabIndex = -1;

        if (guardOverlay)
        {
            guardOverlay->hide();
        }

        if (returnToTerminal)
        {
            int cur = tabs->currentIndex();
            if (cur >= 0 && cur < stack->count())
            {
                if (auto *page = dynamic_cast<TerminalPage *>(stack->widget(cur)))
                {
                    if (page->terminal)
                        page->terminal->setFocus();
                }
            }
            return;
        }

        if (action == PendingAction::CloseTab && tabToClose >= 0)
        {
            closeTab(tabToClose, true);
        }
        else if (action == PendingAction::CloseWindow)
        {
            forceClosingWindow = true;
            close();
        }
    }

    void setupThemeWatcher()
    {
        themeWatcher = new QFileSystemWatcher(this);

        const QString themePath = sporeThemeFilePath();
        const QString themeDir = QFileInfo(themePath).absolutePath();

        QDir().mkpath(themeDir);
        if (QFileInfo::exists(themeDir))
        {
            themeWatcher->addPath(themeDir);
        }
        if (QFileInfo::exists(themePath))
        {
            themeWatcher->addPath(themePath);
        }

        auto onWatcherTriggered = [this](const QString &) {
            const QString path = sporeThemeFilePath();
            if (QFileInfo::exists(path) && !themeWatcher->files().contains(path))
            {
                themeWatcher->addPath(path);
            }
            syncThemeState(false);
        };

        connect(themeWatcher, &QFileSystemWatcher::fileChanged, this, onWatcherTriggered);
        connect(themeWatcher, &QFileSystemWatcher::directoryChanged, this, onWatcherTriggered);
    }

    void syncThemeState(bool force)
    {
        SporeThemeData spore = readSporeThemeFile();
        const QString fingerprint = QString("%1|%2|%3|%4|%5|%6|%7")
                                        .arg(spore.accent.name())
                                        .arg(spore.bg.name())
                                        .arg(spore.surface.name())
                                        .arg(spore.panel.name())
                                        .arg(spore.text.name())
                                        .arg(spore.textDim.name())
                                        .arg(spore.border.name());

        const bool revisionChanged = (spore.revision >= 0 && spore.revision != lastRevision);
        const bool colorsChanged = (fingerprint != lastThemeFingerprint);

        if (!force && !revisionChanged && !colorsChanged)
        {
            return;
        }

        if (spore.revision >= 0)
        {
            lastRevision = spore.revision;
        }
        lastThemeFingerprint = fingerprint;

        currentTheme = buildThemeFromPalette(QApplication::palette(), spore);
        writePromptFile(currentTheme.accentColor);

        ++bgGeneration;
        activeLogoPath = renderTintedLogoPng(
            sourceSvgLogoPath,
            currentTheme.accentColor,
            bgGeneration,
            activeLogoPath
        );

        applyThemeToUi();
    }

    void applyThemeToUi()
    {
        setStyleSheet(QString(R"(
            QMainWindow {
                background: %1;
            }
        )").arg(currentTheme.windowBg.name()));

        stack->setStyleSheet(QString(R"(
            QStackedWidget {
                background: %1;
                border: none;
            }
        )").arg(currentTheme.windowBg.name()));

        tabHeader->applyTheme(currentTheme);
        if (guardOverlay)
        {
            guardOverlay->applyTheme(currentTheme);
        }

        tabs->setStyleSheet(QString(R"(
            QTabBar {
                background: %1;
                border: none;
            }
            QTabBar::tab {
                background: %1;
                padding: 4px 8px 4px 10px;
                margin: 0px;
                min-width: 95px;
                max-width: 175px;
                height: 30px;
                border: none;
                border-bottom: 2px solid transparent;
            }
            QTabBar::tab:selected {
                background: %2;
                border-bottom: 2px solid %3;
            }
            QTabBar::tab:hover:!selected {
                background: %4;
            }
            QToolButton#tabCloseButton {
                color: %5;
                background: transparent;
                border: none;
                border-radius: 4px;
                font-size: 15px;
                font-weight: 600;
                padding: 0px;
                margin-left: 4px;
            }
            QToolButton#tabCloseButton:hover {
                color: %6;
                background: %4;
            }
        )")
            .arg(currentTheme.tabBarBg.name())
            .arg(currentTheme.windowBg.name())
            .arg(currentTheme.accentColor.name())
            .arg(currentTheme.tabHoverBg.name())
            .arg(currentTheme.mutedColor.name())
            .arg(currentTheme.hoverTextColor.name()));

        for (int i = 0; i < stack->count(); ++i)
        {
            auto *page = dynamic_cast<TerminalPage *>(stack->widget(i));
            if (!page)
                continue;

            page->applyTheme(currentTheme);
            page->applyBackgroundImage(activeLogoPath);
            tabs->setTabTextColor(
                i,
                page->isNanoActive ? currentTheme.mutedColor : currentTheme.accentColor
            );
        }
    }

    QString findLogo()
    {
        QStringList paths = {
            QDir::current().filePath("assets/spor-logo.svg"),
            QDir(QCoreApplication::applicationDirPath()).filePath("../assets/spor-logo.svg"),
            QDir(QCoreApplication::applicationDirPath()).filePath("../../assets/spor-logo.svg"),
            "/usr/share/spor-terminal/spor-logo.svg",
            QDir::home().filePath(".config/spor-terminal/spor-logo.svg")
        };

        for (const QString &path : paths)
        {
            QFileInfo info(path);
            if (info.exists() && info.isFile())
            {
                return info.absoluteFilePath();
            }
        }

        return QString();
    }

    void createCloseButton(int index, QWidget *page)
    {
        auto *closeButton = new QToolButton(tabs);
        closeButton->setObjectName("tabCloseButton");
        closeButton->setText("×");
        closeButton->setToolTip("Закрыть вкладку");
        closeButton->setCursor(Qt::PointingHandCursor);
        closeButton->setAutoRaise(true);
        closeButton->setFixedSize(18, 18);
        closeButton->setFocusPolicy(Qt::NoFocus);

        tabs->setTabButton(index, QTabBar::RightSide, closeButton);

        connect(
            closeButton,
            &QToolButton::clicked,
            this,
            [this, page]() {
                int idx = stack->indexOf(page);
                if (idx >= 0)
                    closeTab(idx, false);
            }
        );
    }

    void refreshTabTitleAndColor(
        int tabIndex,
        TerminalPage *page,
        const QString &rawTitle,
        bool forceNano = false
    )
    {
        if (tabIndex < 0 || !page)
            return;

        const QString trimmed = rawTitle.trimmed();
        bool hasNano = forceNano || trimmed.contains("nano", Qt::CaseInsensitive);

        if (!hasNano)
        {
            page->isNanoActive = false;
            page->hasUnsavedNano = false;
            page->awaitingSaveConfirm = false;

            const QString defaultTitle = page->defaultTabTitle();
            QString displayTitle = trimmed;
            if (displayTitle.isEmpty() || displayTitle.compare("QTermWidget", Qt::CaseInsensitive) == 0)
            {
                displayTitle = defaultTitle;
            }

            tabs->setTabText(tabIndex, displayTitle.left(25));
            tabs->setTabToolTip(tabIndex, displayTitle);
            tabs->setTabTextColor(tabIndex, currentTheme.accentColor);
            return;
        }

        page->isNanoActive = true;
        if (isNanoTitleModified(trimmed))
        {
            page->hasUnsavedNano = true;
        }

        const QString label = page->hasUnsavedNano ? QStringLiteral("~nano") : QStringLiteral("nano");
        tabs->setTabText(tabIndex, label);
        tabs->setTabToolTip(tabIndex, trimmed.isEmpty() ? label : trimmed);
        tabs->setTabTextColor(tabIndex, currentTheme.mutedColor);
    }

    void createTab()
    {
        const int number = nextTabNumber++;
        auto *page = new TerminalPage(number, activeLogoPath, ps1FilePath, currentTheme, stack);

        int stackIndex = stack->addWidget(page);
        int tabIndex = tabs->addTab(page->defaultTabTitle());
        createCloseButton(tabIndex, page);
        tabs->setTabTextColor(tabIndex, currentTheme.accentColor);

        stack->setCurrentIndex(stackIndex);
        tabs->setCurrentIndex(tabIndex);

        QTermWidget *terminal = page->terminal;

        connect(
            terminal,
            &QTermWidget::titleChanged,
            this,
            [this, terminal, page]()
            {
                int idx = stack->indexOf(page);
                if (idx < 0 || idx >= tabs->count())
                    return;

                bool nanoNow = isNanoRunningForShell(terminal->getShellPID());
                refreshTabTitleAndColor(idx, page, terminal->title(), nanoNow);
            }
        );

        terminal->setFocus();
    }

    void closeTab(int index, bool bypassNanoGuard = false)
    {
        if (index < 0 || index >= tabs->count() || index >= stack->count())
            return;

        if (!bypassNanoGuard)
        {
            auto *targetPage = dynamic_cast<TerminalPage *>(stack->widget(index));
            if (targetPage && targetPage->isNanoActive && targetPage->hasUnsavedNano)
            {
                openNanoGuard(index, index);
                return;
            }
        }

        if (tabs->count() == 1)
        {
            if (bypassNanoGuard)
            {
                forceClosingWindow = true;
            }
            close();
            return;
        }

        QWidget *page = stack->widget(index);
        tabs->removeTab(index);
        stack->removeWidget(page);

        if (page)
            page->deleteLater();

        int currentIdx = tabs->currentIndex();
        if (currentIdx >= 0 && currentIdx < stack->count())
        {
            stack->setCurrentIndex(currentIdx);
            if (auto *currentPage = dynamic_cast<TerminalPage *>(stack->widget(currentIdx)))
            {
                if (currentPage->terminal)
                    currentPage->terminal->setFocus();
            }
        }
    }

    void createShortcuts()
    {
        auto *newTab = new QShortcut(QKeySequence("Ctrl+T"), this);
        newTab->setContext(Qt::ApplicationShortcut);
        connect(newTab, &QShortcut::activated, this, [this]() { createTab(); });

        auto *closeShortcut = new QShortcut(QKeySequence("Ctrl+W"), this);
        closeShortcut->setContext(Qt::ApplicationShortcut);
        connect(closeShortcut, &QShortcut::activated, this, [this]() { closeTab(tabs->currentIndex(), false); });

        auto *next = new QShortcut(QKeySequence("Ctrl+Shift+Right"), this);
        next->setContext(Qt::ApplicationShortcut);
        connect(next, &QShortcut::activated, this, [this]() {
            int count = tabs->count();
            if (count > 0)
                tabs->setCurrentIndex((tabs->currentIndex() + 1) % count);
        });

        auto *previous = new QShortcut(QKeySequence("Ctrl+Shift+Left"), this);
        previous->setContext(Qt::ApplicationShortcut);
        connect(previous, &QShortcut::activated, this, [this]() {
            int count = tabs->count();
            if (count > 0)
                tabs->setCurrentIndex((tabs->currentIndex() - 1 + count) % count);
        });

        for (int i = 1; i <= 9; ++i)
        {
            auto *shortcut = new QShortcut(QKeySequence(QString("Ctrl+%1").arg(i)), this);
            shortcut->setContext(Qt::ApplicationShortcut);
            connect(shortcut, &QShortcut::activated, this, [this, i]() {
                if (i <= tabs->count())
                    tabs->setCurrentIndex(i - 1);
            });
        }
    }
};

int main(int argc, char *argv[])
{
    QApplication app(argc, argv);

    app.setApplicationName("СПОР Terminal");
    app.setOrganizationName("SPOR OS");
    app.setApplicationVersion("0.3.0");

    SporTerminal window;
    window.show();

    return app.exec();
}