import QtQuick
import QtQuick3D

Item {
    id: root
    property var sphereGeo: null
    property var arcGeo: null
    property var glowGeo: null
    property var texData: null
    property quaternion globeRot: Qt.quaternion(1, 0, 0, 0)
    property vector3d globePos: Qt.vector3d(0, 0, 0)
    property real camZ: 530
    property real fov: 30
    property real rpx: 250
    property real cx: width / 2
    property real cy: height / 2
    property real keyLight: 1.0
    property real fillLight: 0.45
    property real glow: 0.7
    property bool atmos: true
    property bool pinsOn: true
    property color spaceA: "#04283f"
    property color spaceB: "#000c1b"
    property color rimColor: "#35d8f0"
    property color oceanColor: "#0b4a73"
    property color pinColor: "#35d8f0"
    property color textColor: "#cfeef7"
    property color textOutline: "#021d2e"
    property real edgeDark: 0.5
    property var pinPositions: []
    property int hoverIndex: -1
    property real pinScale: 1.0
    property vector3d homePos: Qt.vector3d(0, 0, 100)
    property vector3d exitPos: Qt.vector3d(0, 0, 100)
    property bool homeOn: false
    property bool exitOn: false
    property color homeColor: "#ef7aee"
    property color exitColor: "#35e08a"
    property color exitRingColor: "#35e08a"
    property real markerScale: 1.0
    property real markerBase: 1.0
    property bool arcOn: false
    property vector3d headPos: Qt.vector3d(0, 0, 100)
    property bool headOn: false
    property color headColor: "#ff5fd2"
    property real homeX: 0
    property real homeY: 0
    property bool homeVis: false
    property real exitX: 0
    property real exitY: 0
    property bool exitVis: false
    property bool homeSphere: true
    property bool exitSphere: true
    property url homeIconSrc: ""
    property url exitIconSrc: ""
    property real homeAx: 0.5
    property real homeAy: 0.5
    property real exitAx: 0.5
    property real exitAy: 0.5
    property real iconPx: 17
    property real ring0: -1
    property real ring1: -1
    property real ringScale: 1.0
    property int labelCount: 0
    property int labelPx: 11
    property var labelData: []
    property var labelTexts: []
    property var labelBold: []
    property string hud: ""
    property string zoomText: "100%"
    property int zoomMargin: 12
    property color zoomRim: "#35d8f0"

    function rgba(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }

    // ---- 2D backdrop: space (always dark), stars and the soft halo of the globe ----
    Canvas {
        id: backdrop
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var w = width, h = height
            var g = ctx.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, Math.max(w, h) * 0.75)
            g.addColorStop(0, root.spaceA)
            g.addColorStop(1, root.spaceB)
            ctx.fillStyle = g
            ctx.fillRect(0, 0, w, h)
            var seed = 7
            for (var i = 0; i < 110; i++) {
                seed = (seed * 16807) % 2147483647; var sx = seed / 2147483647
                seed = (seed * 16807) % 2147483647; var sy = seed / 2147483647
                seed = (seed * 16807) % 2147483647; var sz = seed / 2147483647
                ctx.fillStyle = Qt.rgba(0.62, 0.91, 1.0, (50 + 80 * sz) / 255)
                ctx.beginPath(); ctx.arc(sx * w, sy * h, 0.6 + sz * 0.9, 0, 6.2832); ctx.fill()
            }
            if (root.atmos) {
                var R = root.rpx
                var halo = ctx.createRadialGradient(root.cx, root.cy, 0, root.cx, root.cy, R * 1.42)
                var s0 = 1 / 1.42
                halo.addColorStop(0, root.rgba(root.rimColor, 0))
                halo.addColorStop(s0 - 0.01, root.rgba(root.rimColor, 150 * root.glow / 255))
                halo.addColorStop(s0 + 0.06, root.rgba(root.rimColor, 70 * root.glow / 255))
                halo.addColorStop(s0 + 0.16, root.rgba(root.rimColor, 22 * root.glow / 255))
                halo.addColorStop(1, root.rgba(root.rimColor, 0))
                ctx.fillStyle = halo
                ctx.beginPath(); ctx.arc(root.cx, root.cy, R * 1.42, 0, 6.2832); ctx.fill()
            }
        }
    }
    Connections { target: root
        function onRpxChanged() { backdrop.requestPaint() }
        function onCxChanged() { backdrop.requestPaint() }
        function onCyChanged() { backdrop.requestPaint() }
        function onGlowChanged() { backdrop.requestPaint() }
        function onAtmosChanged() { backdrop.requestPaint() }
        function onRimColorChanged() { backdrop.requestPaint() }
        function onWidthChanged() { backdrop.requestPaint() }
        function onHeightChanged() { backdrop.requestPaint() }
    }

    // ---- the real 3D scene ----
    View3D {
        id: view3d
        anchors.fill: parent
        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }
        PerspectiveCamera { position: Qt.vector3d(0, 0, root.camZ); fieldOfView: root.fov; clipNear: 20; clipFar: 3000 }
        DirectionalLight { eulerRotation.x: -28; eulerRotation.y: -38; brightness: root.keyLight }
        DirectionalLight { eulerRotation.x: 22; eulerRotation.y: 140; brightness: root.fillLight }

        Node {
            position: root.globePos          // moves the whole globe on screen, to keep an arc in the middle when zoomed in
            Node {
                rotation: root.globeRot

                // the ocean: a lit sphere
                Model {
                    geometry: root.sphereGeo
                    materials: PrincipledMaterial { baseColor: root.oceanColor; roughness: 0.8; metalness: 0.0; specularAmount: 0.04 }
                }
                // the land dots (and borders, outlines): a texture on a slightly larger sphere, glowing by itself
                Model {
                    geometry: root.sphereGeo
                    scale: Qt.vector3d(1.003, 1.003, 1.003)
                    materials: PrincipledMaterial {
                        lighting: PrincipledMaterial.NoLighting
                        alphaMode: PrincipledMaterial.Blend
                        baseColorMap: Texture {
                            textureData: root.texData
                            generateMipmaps: true
                            mipFilter: Texture.Linear
                            minFilter: Texture.Linear
                            magFilter: Texture.Linear
                        }
                    }
                }
                // the 57 pins
                Repeater3D {
                    model: root.pinsOn ? root.pinPositions : []
                    delegate: Model {
                        source: "#Sphere"
                        position: modelData
                        property real s: (index === root.hoverIndex ? 0.034 : 0.014) * root.pinScale
                        scale: Qt.vector3d(s, s, s)
                        materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: index === root.hoverIndex ? "#ffffff" : root.pinColor }
                    }
                }
                // home and exit markers
                Model {
                    visible: root.homeOn && root.homeSphere
                    source: "#Sphere"
                    position: root.homePos
                    scale: Qt.vector3d(0.045 * root.markerBase, 0.045 * root.markerBase, 0.045 * root.markerBase)
                    materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: root.homeColor }
                }
                Model {
                    visible: root.exitOn && root.exitSphere
                    source: "#Sphere"
                    position: root.exitPos
                    scale: Qt.vector3d(0.045 * root.markerScale * root.markerBase, 0.045 * root.markerScale * root.markerBase, 0.045 * root.markerScale * root.markerBase)
                    materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: root.exitColor }
                }
                // the arc: a soft wide tube and a thin bright one
                Model {
                    visible: root.arcOn
                    geometry: root.glowGeo
                    materials: PrincipledMaterial {
                        lighting: PrincipledMaterial.NoLighting; vertexColorsEnabled: true
                        alphaMode: PrincipledMaterial.Blend; cullMode: Material.NoCulling
                    }
                }
                Model {
                    visible: root.arcOn
                    geometry: root.arcGeo
                    materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; vertexColorsEnabled: true; cullMode: Material.NoCulling }
                }
                // the bright head of the arc while it is drawn
                Model {
                    visible: root.headOn
                    source: "#Sphere"
                    position: root.headPos
                    scale: Qt.vector3d(0.05 * root.markerBase, 0.05 * root.markerBase, 0.05 * root.markerBase)
                    materials: PrincipledMaterial { lighting: PrincipledMaterial.NoLighting; baseColor: "#ffffff" }
                }
                Model {
                    visible: root.headOn
                    source: "#Sphere"
                    position: root.headPos
                    scale: Qt.vector3d(0.12 * root.markerBase, 0.12 * root.markerBase, 0.12 * root.markerBase)
                    materials: PrincipledMaterial {
                        lighting: PrincipledMaterial.NoLighting; alphaMode: PrincipledMaterial.Blend
                        baseColor: Qt.rgba(root.headColor.r, root.headColor.g, root.headColor.b, 0.35)
                    }
                }
            }
        }
    }

    // ---- 2D layer on top: soft edge of the sphere, rim light, pulse rings, names ----
    Canvas {
        id: rim
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var R = root.rpx
            var edge = ctx.createRadialGradient(root.cx, root.cy, 0, root.cx, root.cy, R)
            edge.addColorStop(0, root.rgba(root.spaceB, 0))
            edge.addColorStop(0.62, root.rgba(root.spaceB, 0))
            edge.addColorStop(1, root.rgba(root.spaceB, root.edgeDark))
            ctx.fillStyle = edge
            ctx.beginPath(); ctx.arc(root.cx, root.cy, R, 0, 6.2832); ctx.fill()
            var lit = ctx.createRadialGradient(root.cx, root.cy, 0, root.cx, root.cy, R)
            lit.addColorStop(0, root.rgba(root.rimColor, 0))
            lit.addColorStop(0.84, root.rgba(root.rimColor, 0))
            lit.addColorStop(1, root.rgba(root.rimColor, 130 * root.glow / 255))
            ctx.fillStyle = lit
            ctx.beginPath(); ctx.arc(root.cx, root.cy, R, 0, 6.2832); ctx.fill()
            ctx.strokeStyle = root.rgba(root.rimColor, (110 + 90 * root.glow) / 255)
            ctx.lineWidth = 1.2
            ctx.beginPath(); ctx.arc(root.cx, root.cy, R, 0, 6.2832); ctx.stroke()
        }
    }
    Connections { target: root
        function onRpxChanged() { rim.requestPaint() }
        function onCxChanged() { rim.requestPaint() }
        function onCyChanged() { rim.requestPaint() }
        function onGlowChanged() { rim.requestPaint() }
        function onSpaceBChanged() { rim.requestPaint() }
        function onRimColorChanged() { rim.requestPaint() }
        function onEdgeDarkChanged() { rim.requestPaint() }
    }

    Rectangle {
        visible: root.exitVis && root.ring0 >= 0
        property real r: (5 + 24 * root.ring0) * root.ringScale
        x: root.exitX - r; y: root.exitY - r; width: 2 * r; height: 2 * r; radius: r; color: "transparent"
        border.width: 1.8; border.color: root.rgba(root.exitRingColor, (200 * (1 - root.ring0) * (0.4 + 0.6 * root.glow)) / 255)
    }
    Rectangle {
        visible: root.exitVis && root.ring1 >= 0
        property real r: (5 + 24 * root.ring1) * root.ringScale
        x: root.exitX - r; y: root.exitY - r; width: 2 * r; height: 2 * r; radius: r; color: "transparent"
        border.width: 1.8; border.color: root.rgba(root.exitRingColor, (200 * (1 - root.ring1) * (0.4 + 0.6 * root.glow)) / 255)
    }
    Image {
        visible: !root.homeSphere && root.homeVis
        source: root.homeIconSrc
        width: root.iconPx; height: root.iconPx
        x: root.homeX - root.homeAx * root.iconPx; y: root.homeY - root.homeAy * root.iconPx
        smooth: true; mipmap: true
    }
    Image {
        visible: !root.exitSphere && root.exitVis
        source: root.exitIconSrc
        width: root.iconPx; height: root.iconPx
        x: root.exitX - root.exitAx * root.iconPx; y: root.exitY - root.exitAy * root.iconPx
        scale: root.markerScale
        smooth: true; mipmap: true
    }
    Repeater {
        model: 70
        Text {
            visible: index < root.labelCount
            x: root.labelData[index * 2] !== undefined ? root.labelData[index * 2] : 0
            y: root.labelData[index * 2 + 1] !== undefined ? root.labelData[index * 2 + 1] : 0
            text: root.labelTexts[index] !== undefined ? root.labelTexts[index] : ""
            color: root.textColor
            font.pixelSize: root.labelPx + (root.labelBold[index] ? 1 : 0)
            font.weight: root.labelBold[index] ? Font.DemiBold : Font.Medium
            style: Text.Outline
            styleColor: root.rgba(root.textOutline, 0.8)
        }
    }
    Rectangle {
        x: root.zoomMargin; y: root.zoomMargin
        width: zoomLabel.width + 14; height: zoomLabel.height + 6
        radius: 5; color: Qt.rgba(78 / 255, 86 / 255, 98 / 255, 185 / 255)
        Text {
            id: zoomLabel
            anchors.centerIn: parent
            text: root.zoomText; color: root.zoomRim
            font.pixelSize: 13; font.bold: true
        }
    }
    Text {
        x: 10; y: root.height - height - 8; text: root.hud; color: Qt.rgba(0.81, 0.93, 0.97, 0.7); font.family: "monospace"; font.pixelSize: 11
    }
}
