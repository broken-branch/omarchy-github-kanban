import QtQuick
import QtQuick.Window
import Quickshell
import "Bridge.js" as Bridge
import "Commons"
import "views/Time.js" as Time

RequestQueue {
    id: root

    property var window: null
    property var header: null
    property var board: null
    property var setup: null
    property var keyCatcher: null
    property var config: ({
            "version": 1,
            "activeRepo": null,
            "repositories": []
        })
    property var snapshots: ({})
    property var snapshotErrors: ({})
    property var snapshotRetryAts: ({})
    property var currentSnapshot: ({
            "items": [],
            "counts": {}
        })
    property var selectedCard: null
    property string detailCardId: ""
    property var detailItem: null
    property bool detailOpen: false
    property bool detailLoading: false
    property string detailError: ""
    property bool startInSetup: false
    property bool addingRepository: false
    property bool snapshotLoading: false
    property string actionError: ""
    property string configStatus: "loading"
    property string configError: ""
    property bool authOpen: false
    property bool authLoading: false
    property var authStatus: null
    property string authError: ""
    property string authOwner: ""
    property bool authChoicePending: false

    property string activeRepo: ""
    readonly property var repositories: config && config.repositories ? config.repositories : []
    readonly property var repositoryOptions: Bridge.repositoryOptions(repositories)
    readonly property string contentMode: Bridge.contentMode(configStatus, repositories.length, addingRepository)
    readonly property var activeEntry: Bridge.repositoryEntry(repositories, activeRepo)
    readonly property string activePath: activeEntry && activeEntry.path ? String(activeEntry.path) : ""
    readonly property bool narrow: window.width - 2 * Style.space(14) - detailDrawerWidth < board.minimumDrawerBoardWidth
    readonly property real detailDrawerWidth: Math.min(400, Math.max(320, window.width * 0.38))

    function hasOwn(object, key) {
        return object && Object.prototype.hasOwnProperty.call(object, key);
    }

    function setMapValue(propertyName, key, value) {
        var changed = Bridge.copyMap(root[propertyName]);
        changed[key] = value;
        root[propertyName] = changed;
    }

    function open() {
        refreshTimer.start();
        loadConfig();
        if (keyCatcher)
            Qt.callLater(() => keyCatcher.forceActiveFocus());
    }

    function setWindowVisible(visible) {
        if (visible)
            refreshTimer.start();
        else
            refreshTimer.stop();
    }

    function loadConfig() {
        configStatus = "loading";
        configError = "";
        enqueue("config", [], "config", 15000, {});
    }

    function close() {
        refreshTimer.stop();
        backend.deadline.stop();
        requestQueue = [];
        latestRequest = ({});
        if (backend.running)
            backend.running = false;
    }

    function requestClose() {
        window.contentItem.Window.window.close();
    }

    function handleSuccess(request, data) {
        actionError = "";
        if (Bridge.isConfigCommand(request.command)) {
            manager.publishConfig(root, data, request);
            return;
        }
        if (request.command === "auth-status") {
            authLoading = false;
            authError = "";
            authStatus = data;
            return;
        }
        if (request.command === "snapshot") {
            snapshotLoading = false;
            setMapValue("snapshots", request.context.repo, data);
            var changedErrors = Bridge.copyMap(snapshotErrors);
            delete changedErrors[request.context.repo];
            snapshotErrors = changedErrors;
            var changedRetries = Bridge.copyMap(snapshotRetryAts);
            delete changedRetries[request.context.repo];
            snapshotRetryAts = changedRetries;
            if (request.context.repo === activeRepo)
                currentSnapshot = data;
            return;
        }
        if (request.command === "detail") {
            if (!Bridge.isCurrentDetail(detailOpen, detailCardId, request.context.cardId))
                return;
            detailLoading = false;
            detailError = "";
            detailItem = data;
        }
    }

    function applyConfig(data, context, local) {
        var retained = Bridge.retainAccessCompatibleCache(config, data, snapshots, snapshotErrors);
        snapshots = retained.snapshots;
        snapshotErrors = retained.errors;
        snapshotRetryAts = Bridge.retainAccessCompatibleCache(config, data, snapshotRetryAts, {}).snapshots;
        var previousRepo = activeRepo;
        var previousMode = Bridge.accessMode(config, activeRepo);
        var wasLoading = configStatus !== "ready";
        config = data;
        if (context.selectedRepo || !activeRepo || !Bridge.repositoryEntry(repositories, activeRepo))
            activeRepo = context.selectedRepo || config.activeRepo || "";
        if (authOwner)
            authChoicePending = Bridge.accessPending(config, authOwner + "/repository");
        configStatus = "ready";
        configError = "";
        if (local) {
            addingRepository = startInSetup;
            startInSetup = false;
            setup.errorMessage = "";
        }
        var changed = previousRepo !== activeRepo || previousMode !== Bridge.accessMode(config, activeRepo);
        if (changed) {
            requestQueue = Bridge.invalidateCredentialReads("", latestRequest, requestQueue, activeRequest);
            snapshotLoading = false;
        }
        if (changed || wasLoading)
            showActiveSnapshot();
        var pendingOwner = Bridge.accessPending(config, activeRepo) ? Bridge.ownerForRepo(activeRepo) : "";
        if (context.onboardOwner) {
            openAuth(context.onboardOwner);
        } else if (pendingOwner) {
            openAuth(pendingOwner);
        } else if (authOpen && authOwner) {
            checkAuth();
        }
        if ((changed || wasLoading) && activeRepo && !Bridge.accessPending(config, activeRepo))
            refreshSnapshot(false);
    }

    function handleFailure(request, code, message, retryAt) {
        var display = code === "rate_limited" && retryAt ? "GitHub rate limit reached; retrying at " + Time.clock(retryAt) : message + " (" + code + ")";
        if (request.command === "snapshot") {
            snapshotLoading = false;
            setMapValue("snapshotErrors", request.context.repo, display);
            var retries = Bridge.copyMap(snapshotRetryAts);
            if (code === "rate_limited" && retryAt)
                retries[request.context.repo] = retryAt;
            else
                delete retries[request.context.repo];
            snapshotRetryAts = retries;
            return;
        }
        if (request.command === "detail") {
            if (!Bridge.isCurrentDetail(detailOpen, detailCardId, request.context.cardId))
                return;
            detailLoading = false;
            detailError = display;
            return;
        }
        if (request.command === "config") {
            configStatus = "error";
            configError = display;
        } else if (request.command === "windows-set" && request.context.windowsWrite) {
            manager.windowsWriteFailed();
        } else if (request.command === "repo-add")
            setup.errorMessage = display;
        else if (request.command === "auth-set" || request.command === "auth-status" || request.command === "open-token-page" || request.command === "store-token" || request.command === "gh-login") {
            authLoading = false;
            authError = Bridge.authErrorText(code, message);
        } else
            actionError = display;
    }

    function showActiveSnapshot() {
        selectedCard = null;
        detailCardId = "";
        detailOpen = false;
        detailLoading = false;
        detailItem = null;
        detailError = "";
        board.selectedCardId = "";
        currentSnapshot = Bridge.snapshotForConfig({
            activeRepo: activeRepo,
            access: config.access
        }, snapshots);
    }

    function refreshSnapshot(force) {
        if (!activeRepo || Bridge.accessPending(config, activeRepo))
            return;
        if (force === false && Bridge.retryPending(snapshotRetryAts[activeRepo]))
            return;
        snapshotLoading = true;
        enqueue("snapshot", ["--repo", activeRepo], "snapshot:" + activeRepo, 45000, {
            "repo": activeRepo
        });
    }

    function addRepository(repo, path) {
        var argumentsList = ["--repo", repo];
        if (path)
            argumentsList.push("--path", path);
        var owner = Bridge.ownerForRepo(repo);
        enqueue("repo-add", argumentsList, "config-mutation", 15000, {
            "selectedRepo": repo,
            "onboardOwner": Bridge.hasOwner(repositories, owner) ? "" : owner
        });
    }

    function removeRepository(repo) {
        enqueue("repo-remove", ["--repo", repo], "config-mutation", 15000, {});
    }

    function openAuth(owner) {
        authOwner = owner || Bridge.ownerForRepo(activeRepo);
        if (!authOwner)
            return;
        closeDetail();
        authOpen = true;
        authChoicePending = Bridge.accessPending(config, authOwner + "/repository");
        authStatus = null;
        authError = "";
        if (!authChoicePending)
            checkAuth();
    }

    function closeAuth() {
        if (authChoicePending) {
            requestClose();
            return;
        }
        authOpen = false;
        authLoading = false;
        authError = "";
        Qt.callLater(() => header.focusSearch());
    }

    function checkAuth() {
        if (!authOwner)
            return;
        authLoading = true;
        authStatus = null;
        authError = "";
        enqueue("auth-status", ["--owner", authOwner], "auth-status:" + authOwner, 15000, {
            "owner": authOwner
        });
    }

    function setAuthMode(mode) {
        if (!authOwner)
            return;
        if (mode === Bridge.accessMode(config, authOwner + "/repository"))
            return;
        authLoading = true;
        authStatus = null;
        authError = "";
        enqueue("auth-set", ["--owner", authOwner, "--mode", mode], "config-mutation", 15000, {});
    }

    function invalidateAuthOwner() {
        manager.invalidateCredentials(authOwner);
    }

    function invalidateCredentials(owner) {
        requestQueue = Bridge.invalidateCredentialReads(owner, latestRequest, requestQueue, activeRequest);
        if (!owner || Bridge.ownerForRepo(activeRepo).toLowerCase() === owner.toLowerCase())
            snapshotLoading = false;
        var retained = owner ? Bridge.invalidateOwnerCache(owner, snapshots, snapshotErrors) : {
            snapshots: {},
            errors: {}
        };
        snapshots = retained.snapshots;
        snapshotErrors = retained.errors;
        snapshotRetryAts = owner ? Bridge.invalidateOwnerCache(owner, snapshotRetryAts, {}).snapshots : ({});
        showActiveSnapshot();
    }

    function openTokenPage() {
        enqueue("open-token-page", ["--owner", authOwner], "auth-action", 15000, {});
    }

    function storeToken() {
        invalidateAuthOwner();
        authStatus = null;
        authError = "Token terminal opened. Paste the token there, then retry the connection.";
        enqueue("store-token", ["--owner", authOwner], "auth-action", 15000, {});
    }

    function connectGh() {
        manager.invalidateCredentials("");
        authStatus = null;
        authError = "GitHub CLI login opened in the terminal. Complete it there, then retry the connection.";
        enqueue("gh-login", [], "auth-action", 15000, {});
    }

    function retryAuth() {
        invalidateAuthOwner();
        checkAuth();
        if (activeRepo)
            refreshSnapshot();
    }

    function cancelSetup() {
        if (setup.busy)
            return;
        setup.errorMessage = "";
        if (repositories.length > 0) {
            addingRepository = false;
            Qt.callLater(() => header.focusAdd());
        } else {
            requestClose();
        }
    }

    function openProject(repo) {
        enqueue("open-project", ["--repo", repo], "open-project", 15000, {});
    }

    function openMergedList() {
        enqueue("open-list", ["--repo", activeRepo, "--kind", "merged"], "open-list", 15000, {});
    }

    function openItem(card) {
        if (!card)
            return;
        enqueue("open-item", ["--repo", card.repo, "--kind", card.kind, "--number", String(card.number)], "open-item", 15000, {});
    }

    function showDetail(card, forceRetry) {
        if (!card)
            return;
        if (!Bridge.shouldRequestDetail(detailOpen, detailCardId, card.id, forceRetry))
            return;
        selectedCard = card;
        detailCardId = card.id;
        detailItem = null;
        detailError = "";
        detailLoading = true;
        detailOpen = true;
        enqueue("detail", ["--repo", card.repo, "--kind", card.kind, "--number", String(card.number)], "detail", 15000, {
            "cardId": card.id,
            "repo": card.repo,
            "kind": card.kind,
            "number": card.number
        });
    }

    function closeDetail() {
        detailCardId = "";
        detailOpen = false;
        detailLoading = false;
        detailError = "";
        detailItem = null;
        Qt.callLater(() => board.forceActiveFocus());
    }

    Timer {
        id: refreshTimer

        interval: 300000
        repeat: true
        running: false
        onTriggered: root.refreshSnapshot(false)
    }
}
