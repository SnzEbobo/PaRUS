package com.example.parus

import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodChannel
import kotlin.math.roundToInt

class MainActivity : FlutterActivity(), SensorEventListener {
    private val METHOD_CHANNEL = "ru.parus.app/sensors_ctrl"
    private val EVENT_CHANNEL = "ru.parus.app/sensors_stream"

    private lateinit var sensorManager: SensorManager
    private var rotationSensor: Sensor? = null
    private var eventSink: EventChannel.EventSink? = null

    // Режим крепления: "VERTICAL" (на мачте/кокпите) или "FLAT" (плашмя на палубе)
    private var mountMode: String = "VERTICAL"
    private var heelOffsetDeg: Double = 0.0
    private var pitchOffsetDeg: Double = 0.0
    private var rawHeelDeg: Double = 0.0
    private var rawPitchDeg: Double = 0.0
    private var smoothedHeelDeg: Double = 0.0
    private var smoothedPitchDeg: Double = 0.0
    private var azimuthDeg: Double = 0.0

    private val rotationMatrix = FloatArray(9)
    private val remappedMatrix = FloatArray(9)
    private val orientationAngles = FloatArray(3)

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        sensorManager = getSystemService(Context.SENSOR_SERVICE) as SensorManager
        rotationSensor = sensorManager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, METHOD_CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "setMountMode" -> {
                    val mode = call.argument<String>("mode") ?: "VERTICAL"
                    mountMode = mode
                    result.success(mountMode)
                }
                "calibrateZero" -> {
                    heelOffsetDeg = rawHeelDeg
                    pitchOffsetDeg = rawPitchDeg
                    smoothedHeelDeg = 0.0
                    smoothedPitchDeg = 0.0
                    result.success(mapOf("heelOffset" to heelOffsetDeg, "pitchOffset" to pitchOffsetDeg))
                }
                "setOffsets" -> {
                    heelOffsetDeg = call.argument<Double>("heelOffset") ?: 0.0
                    pitchOffsetDeg = call.argument<Double>("pitchOffset") ?: 0.0
                    result.success(true)
                }
                else -> result.notImplemented()
            }
        }

        EventChannel(flutterEngine.dartExecutor.binaryMessenger, EVENT_CHANNEL).setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink?) {
                    eventSink = events
                    rotationSensor?.let {
                        sensorManager.registerListener(this@MainActivity, it, SensorManager.SENSOR_DELAY_UI)
                    }
                }

                override fun onCancel(arguments: Any?) {
                    sensorManager.unregisterListener(this@MainActivity)
                    eventSink = null
                }
            }
        )
    }

    override fun onSensorChanged(event: SensorEvent) {
        if (event.sensor.type == Sensor.TYPE_ROTATION_VECTOR) {
            SensorManager.getRotationMatrixFromVector(rotationMatrix, event.values)

            if (mountMode == "VERTICAL") {
                // Вертикальное крепление на мачте экраном к рулевому: переназначаем ось Z на горизонтальную ось камеры
                SensorManager.remapCoordinateSystem(
                    rotationMatrix,
                    SensorManager.AXIS_X,
                    SensorManager.AXIS_Z,
                    remappedMatrix
                )
            } else {
                // Горизонтальное крепление плашмя на палубе
                SensorManager.remapCoordinateSystem(
                    rotationMatrix,
                    SensorManager.AXIS_X,
                    SensorManager.AXIS_Y,
                    remappedMatrix
                )
            }

            SensorManager.getOrientation(remappedMatrix, orientationAngles)
            val az = (Math.toDegrees(orientationAngles[0].toDouble()) + 360.0) % 360.0
            val pitch = Math.toDegrees(orientationAngles[1].toDouble())
            val roll = Math.toDegrees(orientationAngles[2].toDouble())

            rawPitchDeg = pitch
            rawHeelDeg = roll

            val calHeel = rawHeelDeg - heelOffsetDeg
            val calPitch = rawPitchDeg - pitchOffsetDeg

            // Фильтр нижних частот для подавления вибрации на волне
            smoothedHeelDeg = smoothedHeelDeg * 0.8 + calHeel * 0.2
            smoothedPitchDeg = smoothedPitchDeg * 0.8 + calPitch * 0.2
            azimuthDeg = az

            eventSink?.success(
                mapOf(
                    "heel" to (smoothedHeelDeg * 10.0).roundToInt() / 10.0,
                    "pitch" to (smoothedPitchDeg * 10.0).roundToInt() / 10.0,
                    "azimuth" to (azimuthDeg * 10.0).roundToInt() / 10.0
                )
            )
        }
    }

    override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) = Unit
}
