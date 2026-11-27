package org.jellyfin.mobile.ui

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PathMeasure
import android.graphics.RectF
import android.os.SystemClock
import android.util.AttributeSet
import android.view.View
import kotlin.math.PI
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin

/**
 * Animated SkriFlix emblem replicating the captive portal's SVG/CSS animation:
 * 1) Play triangle bounces in (0..550ms)
 * 2) Three concentric cyan signal arcs charge sequentially (300..1440ms)
 * 3) Lock pulse + expanding shockwave ring at completion (1386..2270ms)
 * 4) Continuous subtle cyan steady-glow pulse on the arcs (2200ms+)
 */
class SkriFlixLogoView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0,
) : View(context, attrs, defStyleAttr) {

    private var startTimeMs: Long = SystemClock.uptimeMillis()

    private val boxRect = RectF(0f, 0f, 100f, 100f)
    private val ringRect = RectF(-4f, -4f, 104f, 104f)
    private val tempRect = RectF()

    private val playPath = Path().apply {
        moveTo(10f, 41f)
        lineTo(50f, 65f)
        lineTo(10f, 89f)
        close()
    }
    private val transformedPlayPath = Path()
    private val playMatrix = Matrix()

    private val arcPaths = listOf(
        createArcPath(25f),
        createArcPath(41f),
        createArcPath(57f),
    )
    private val arcMeasures = arcPaths.map { PathMeasure(it, false) }
    private val arcLengths = arcMeasures.map { it.length }
    private val arcSegmentPath = Path()

    private val cardBgPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.FILL
        color = Color.argb(204, 10, 18, 34) // #0A1222 @ 80%
    }

    private val cardBorderPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 2.2f
        color = Color.argb(72, 0, 247, 255) // #00F7FF @ 28%
    }

    private val ringPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeWidth = 3.2f
        color = Color.rgb(0, 247, 255)
    }

    private val playGlowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 17.5f
        color = Color.rgb(56, 158, 242)
    }

    private val playPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 10.5f
        color = Color.rgb(56, 158, 242)
    }

    private val arcGlowPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 17f
        color = Color.rgb(0, 247, 255)
    }

    private val arcPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeCap = Paint.Cap.ROUND
        strokeWidth = 9.5f
        color = Color.rgb(0, 247, 255)
    }

    fun restartAnimation() {
        startTimeMs = SystemClock.uptimeMillis()
        postInvalidateOnAnimation()
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        postInvalidateOnAnimation()
    }

    override fun onVisibilityChanged(changedView: View, visibility: Int) {
        super.onVisibilityChanged(changedView, visibility)
        if (visibility == VISIBLE && isAttachedToWindow) {
            postInvalidateOnAnimation()
        }
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        val h = height.toFloat()
        if (w <= 0f || h <= 0f) return

        val elapsed = (SystemClock.uptimeMillis() - startTimeMs).coerceAtLeast(0L)

        // Reserve space around the 100x100 emblem so 1.14x lock bounce and 1.48x shockwave never clip
        val scale = min(w, h) / 156f
        val offsetX = (w - 100f * scale) * 0.5f
        val offsetY = (h - 100f * scale) * 0.5f

        val baseSave = canvas.save()
        canvas.translate(offsetX, offsetY)
        canvas.scale(scale, scale)

        // Draw subtle backdrop card (.brand-mark) + shockwave ring (.brand-mark::after)
        val lockState = computeLockTransform(elapsed)
        val cardSave = canvas.save()
        canvas.scale(lockState.cardScale, lockState.cardScale, 50f, 50f)
        canvas.drawRoundRect(boxRect, 22f, 22f, cardBgPaint)
        canvas.drawRoundRect(boxRect, 22f, 22f, cardBorderPaint)
        canvas.restoreToCount(cardSave)

        if (elapsed in 1420L..2270L) {
            val rp = ((elapsed - 1420L).toFloat() / 850f).coerceIn(0f, 1f)
            val re = easeOutExpo(rp)
            val ringScale = lerp(0.92f, 1.48f, re)
            val ringAlpha = ((1f - re) * 0.95f * 255f).toInt().coerceIn(0, 255)
            ringPaint.alpha = ringAlpha
            val rs = canvas.save()
            canvas.scale(ringScale, ringScale, 50f, 50f)
            tempRect.set(ringRect)
            canvas.drawRoundRect(tempRect, 24f, 24f, ringPaint)
            canvas.restoreToCount(rs)
        }

        // Apply final lock scale + rotation + glow multiplier to the SVG emblem
        val emblemSave = canvas.save()
        canvas.rotate(lockState.rotDeg, 50f, 50f)
        canvas.scale(lockState.scale, lockState.scale, 50f, 50f)

        // 1. Play triangle (0..550ms)
        drawPlayTriangle(canvas, elapsed, lockState.glowBoost)

        // 2. Three concentric antenna arcs
        drawArc(canvas, 0, elapsed, startMs = 300L, durMs = 420L, glowPhaseOffsetMs = 0L, lockBoost = lockState.glowBoost)
        drawArc(canvas, 1, elapsed, startMs = 620L, durMs = 450L, glowPhaseOffsetMs = 250L, lockBoost = lockState.glowBoost)
        drawArc(canvas, 2, elapsed, startMs = 960L, durMs = 480L, glowPhaseOffsetMs = 500L, lockBoost = lockState.glowBoost)

        canvas.restoreToCount(emblemSave)
        canvas.restoreToCount(baseSave)

        if (isAttachedToWindow && visibility == VISIBLE) {
            postInvalidateOnAnimation()
        }
    }

    private fun drawPlayTriangle(canvas: Canvas, elapsed: Long, lockBoost: Float) {
        val t = (elapsed.toFloat() / 550f).coerceIn(0f, 1f)
        val alpha: Float
        val pScale: Float
        val pRot: Float
        if (t < 0.70f) {
            val u = easeOutCubic(t / 0.70f)
            alpha = u
            pScale = lerp(0.40f, 1.08f, u)
            pRot = lerp(-12f, 2f, u)
        } else {
            val u = easeOutCubic((t - 0.70f) / 0.30f)
            alpha = 1f
            pScale = lerp(1.08f, 1.0f, u)
            pRot = lerp(2f, 0f, u)
        }

        if (alpha <= 0.01f) return

        playMatrix.reset()
        playMatrix.setScale(pScale, pScale, 28f, 65f)
        playMatrix.postRotate(pRot, 28f, 65f)
        transformedPlayPath.reset()
        playPath.transform(playMatrix, transformedPlayPath)

        val baseAlpha = (alpha * 255f).toInt().coerceIn(0, 255)
        playGlowPaint.color = Color.rgb(56, 158, 242)
        playGlowPaint.alpha = (alpha * (76f + 60f * lockBoost)).toInt().coerceIn(0, 255)
        canvas.drawPath(transformedPlayPath, playGlowPaint)

        playPaint.color = lerpColor(Color.rgb(56, 158, 242), Color.rgb(130, 210, 255), lockBoost * 0.55f)
        playPaint.alpha = baseAlpha
        canvas.drawPath(transformedPlayPath, playPaint)
    }

    private fun drawArc(
        canvas: Canvas,
        index: Int,
        elapsed: Long,
        startMs: Long,
        durMs: Long,
        glowPhaseOffsetMs: Long,
        lockBoost: Float,
    ) {
        if (elapsed < startMs) return
        val rawP = ((elapsed - startMs).toFloat() / durMs.toFloat()).coerceIn(0f, 1f)
        val segProgress = easeOutCubic(rawP)
        val totalLen = arcLengths[index]
        if (totalLen <= 0f || segProgress <= 0f) return

        arcSegmentPath.reset()
        arcMeasures[index].getSegment(0f, totalLen * segProgress, arcSegmentPath, true)

        val chargeAlpha = if (rawP < 0.60f) (rawP / 0.60f) else 1f

        var strokeColor = Color.rgb(0, 247, 255)
        var glowAlpha = 0.28f

        if (rawP < 1f) {
            // Peak brightness around 85% of charge
            val flash = if (rawP < 0.60f) 0f else if (rawP < 0.85f) (rawP - 0.60f) / 0.25f else 1f - ((rawP - 0.85f) / 0.15f)
            strokeColor = lerpColor(Color.rgb(0, 247, 255), Color.rgb(184, 255, 255), flash.coerceIn(0f, 1f))
            glowAlpha = lerp(0.18f, 0.72f, flash.coerceIn(0f, 1f))
        } else if (elapsed >= 2200L) {
            val cycleMs = ((elapsed - 2200L + glowPhaseOffsetMs) % 3600L).toFloat() / 3600f
            val wave = (0.5f - 0.5f * kotlin.math.cos(cycleMs * 2f * PI.toFloat()))
            strokeColor = lerpColor(Color.rgb(0, 247, 255), Color.rgb(122, 255, 255), wave)
            glowAlpha = lerp(0.24f, 0.58f, wave)
        }

        if (lockBoost > 0f) {
            strokeColor = lerpColor(strokeColor, Color.rgb(200, 255, 255), lockBoost * 0.6f)
            glowAlpha = (glowAlpha + 0.45f * lockBoost).coerceAtMost(0.9f)
        }

        arcGlowPaint.color = strokeColor
        arcGlowPaint.alpha = (chargeAlpha * glowAlpha * 255f).toInt().coerceIn(0, 255)
        canvas.drawPath(arcSegmentPath, arcGlowPaint)

        arcPaint.color = strokeColor
        arcPaint.alpha = (chargeAlpha * 255f).toInt().coerceIn(0, 255)
        canvas.drawPath(arcSegmentPath, arcPaint)
    }

    private data class LockState(
        val scale: Float,
        val rotDeg: Float,
        val glowBoost: Float,
        val cardScale: Float,
    )

    private fun computeLockTransform(elapsed: Long): LockState {
        // Matches skriFinalLock over 2100ms: 0..66% hold, 66..74% surge 1.14 / -3deg, 74..84% rebound 0.96 / +1deg, 84..100% settle
        if (elapsed >= 2100L) return LockState(1f, 0f, 0f, 1f)
        val p = elapsed.toFloat() / 2100f
        return when {
            p < 0.66f -> LockState(1f, 0f, 0f, 1f)
            p < 0.74f -> {
                val u = easeOutCubic((p - 0.66f) / 0.08f)
                LockState(lerp(1f, 1.14f, u), lerp(0f, -3f, u), u, lerp(1f, 1.05f, u))
            }
            p < 0.84f -> {
                val u = easeOutCubic((p - 0.74f) / 0.10f)
                LockState(lerp(1.14f, 0.96f, u), lerp(-3f, 1f, u), lerp(1f, 0.35f, u), lerp(1.05f, 0.99f, u))
            }
            else -> {
                val u = easeOutCubic((p - 0.84f) / 0.16f)
                LockState(lerp(0.96f, 1f, u), lerp(1f, 0f, u), lerp(0.35f, 0f, u), lerp(0.99f, 1f, u))
            }
        }
    }

    companion object {
        private fun createArcPath(radius: Float): Path = Path().apply {
            val oval = RectF(35f - radius, 64f - radius, 35f + radius, 64f + radius)
            addArc(oval, -90f, 90f)
        }

        private fun easeOutCubic(t: Float): Float {
            val inv = 1f - t.coerceIn(0f, 1f)
            return 1f - inv * inv * inv
        }

        private fun easeOutExpo(t: Float): Float {
            val c = t.coerceIn(0f, 1f)
            return if (c >= 1f) 1f else 1f - 2f.pow(-10f * c)
        }

        private fun lerp(a: Float, b: Float, t: Float): Float = a + (b - a) * t

        private fun lerpColor(c1: Int, c2: Int, t: Float): Int {
            val c = t.coerceIn(0f, 1f)
            val r = lerp(Color.red(c1).toFloat(), Color.red(c2).toFloat(), c).toInt().coerceIn(0, 255)
            val g = lerp(Color.green(c1).toFloat(), Color.green(c2).toFloat(), c).toInt().coerceIn(0, 255)
            val b = lerp(Color.blue(c1).toFloat(), Color.blue(c2).toFloat(), c).toInt().coerceIn(0, 255)
            return Color.rgb(r, g, b)
        }
    }
}
