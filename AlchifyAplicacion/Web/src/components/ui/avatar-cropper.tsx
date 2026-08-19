import React, { useRef, useState, useEffect } from 'react';
import { View, Image, Modal, Text, StyleSheet, PanResponder, Pressable } from 'react-native';
import * as ImageManipulator from 'expo-image-manipulator';
import MaterialCommunityIcons from '@expo/vector-icons/MaterialCommunityIcons';
import Slider from '@react-native-community/slider';

import { PrimaryButton } from '@/components/ui';
import { colors, radius, spacing, typography } from '@/theme/tokens';

interface AvatarCropperModalProps {
  visible: boolean;
  imageUri: string;
  originalWidth: number;
  originalHeight: number;
  onCancel: () => void;
  onSave: (croppedUri: string) => void;
}

export function AvatarCropperModal({
  visible,
  imageUri,
  originalWidth,
  originalHeight,
  onCancel,
  onSave,
}: AvatarCropperModalProps) {
  const CROP_SIZE = 280;
  const baseScale = CROP_SIZE / Math.min(originalWidth || 1, originalHeight || 1);

  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isProcessing, setIsProcessing] = useState(false);

  // Reset when visible or image changes
  useEffect(() => {
    if (visible) {
      setZoom(1);
      setPan({ x: 0, y: 0 });
    }
  }, [visible, imageUri]);

  // Derived dimensions
  const totalScale = baseScale * zoom;
  const screenImgWidth = originalWidth * totalScale;
  const screenImgHeight = originalHeight * totalScale;

  // Clamping limits
  const maxTx = Math.max(0, (screenImgWidth - CROP_SIZE) / 2);
  const maxTy = Math.max(0, (screenImgHeight - CROP_SIZE) / 2);

  const panValueRef = useRef({ x: 0, y: 0 });
  const limitsRef = useRef({ maxTx: 0, maxTy: 0 });

  useEffect(() => {
    panValueRef.current = pan;
  }, [pan]);

  useEffect(() => {
    limitsRef.current = { maxTx, maxTy };
  }, [maxTx, maxTy]);

  const panRef = useRef({ x: 0, y: 0 });
  
  // useMemo ensures we only create the PanResponder once but use refs to access fresh state
  const panResponder = React.useMemo(() => 
    PanResponder.create({
      onStartShouldSetPanResponder: () => true,
      onMoveShouldSetPanResponder: () => true,
      onPanResponderGrant: () => {
        panRef.current = panValueRef.current;
      },
      onPanResponderMove: (evt, gestureState) => {
        let newX = panRef.current.x + gestureState.dx;
        let newY = panRef.current.y + gestureState.dy;

        const { maxTx: limitX, maxTy: limitY } = limitsRef.current;
        if (newX > limitX) newX = limitX;
        if (newX < -limitX) newX = -limitX;
        if (newY > limitY) newY = limitY;
        if (newY < -limitY) newY = -limitY;

        setPan({ x: newX, y: newY });
      },
      onPanResponderRelease: () => {},
    }), 
  []);

  // Update pan if zoom changes to keep it clamped
  useEffect(() => {
    setPan((currentPan) => {
      let newX = currentPan.x;
      let newY = currentPan.y;
      if (newX > maxTx) newX = maxTx;
      if (newX < -maxTx) newX = -maxTx;
      if (newY > maxTy) newY = maxTy;
      if (newY < -maxTy) newY = -maxTy;
      return { x: newX, y: newY };
    });
  }, [maxTx, maxTy]);

  const handleSave = async () => {
    setIsProcessing(true);
    try {
      // Calculate crop parameters
      const cropWidth = CROP_SIZE / totalScale;
      const cropHeight = CROP_SIZE / totalScale;
      const cropX = (originalWidth - cropWidth) / 2 - (pan.x / totalScale);
      const cropY = (originalHeight - cropHeight) / 2 - (pan.y / totalScale);

      const manipResult = await ImageManipulator.manipulateAsync(
        imageUri,
        [
          {
            crop: {
              originX: Math.max(0, cropX),
              originY: Math.max(0, cropY),
              width: Math.min(originalWidth, cropWidth),
              height: Math.min(originalHeight, cropHeight),
            },
          },
        ],
        { format: ImageManipulator.SaveFormat.PNG, base64: true }
      );
      
      if (!manipResult.base64) {
        throw new Error('No se pudo codificar la imagen recortada.');
      }
      onSave(`data:image/png;base64,${manipResult.base64}`);
    } catch (e) {
      console.error("Error cropping image:", e);
    } finally {
      setIsProcessing(false);
    }
  };

  return (
    <Modal visible={visible} transparent animationType="fade">
      <View style={styles.overlay}>
        <View style={styles.modalCard}>
          <Text style={styles.title}>Encuadrar foto</Text>
          <Text style={styles.subtitle}>Arrastra y haz zoom para ajustar tu logo</Text>

          {/* Crop Area */}
          <View style={[styles.cropContainer, { width: CROP_SIZE, height: CROP_SIZE }]}>
            <View 
              style={[styles.imageWrapper, { width: CROP_SIZE, height: CROP_SIZE }]}
              pointerEvents="none"
            >
              <Image
                source={{ uri: imageUri }}
                style={[
                  styles.image,
                  {
                    width: screenImgWidth,
                    height: screenImgHeight,
                    transform: [
                      { translateX: pan.x },
                      { translateY: pan.y }
                    ]
                  }
                ]}
                resizeMode="contain"
              />
            </View>
            <View style={styles.circleMask} pointerEvents="none" />
            
            {/* Drag Overlay overlay intercepts touch events and avoids browser's default image drag */}
            <View 
              {...panResponder.panHandlers} 
              style={[StyleSheet.absoluteFill, { cursor: 'move' as any }]}
            />
          </View>

          {/* Controls */}
          <View style={styles.controlsRow}>
            <MaterialCommunityIcons name="magnify-minus-outline" size={24} color={colors.ink} />
            <Slider
              style={{ flex: 1, height: 40 }}
              minimumValue={1}
              maximumValue={3}
              value={zoom}
              onValueChange={setZoom}
              minimumTrackTintColor={colors.primary}
              maximumTrackTintColor={colors.line}
              thumbTintColor={colors.primary}
            />
            <MaterialCommunityIcons name="magnify-plus-outline" size={24} color={colors.ink} />
          </View>

          {/* Actions */}
          <View style={styles.actionRow}>
            <PrimaryButton 
              label="Cancelar" 
              tone="quiet" 
              onPress={onCancel}
              disabled={isProcessing}
            />
            <PrimaryButton 
              label="Guardar" 
              icon="check" 
              onPress={handleSave} 
              loading={isProcessing}
            />
          </View>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    backgroundColor: 'rgba(0,0,0,0.7)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: spacing.md,
  },
  modalCard: {
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    padding: spacing.xl,
    width: '100%',
    maxWidth: 400,
    alignItems: 'center',
  },
  title: {
    fontFamily: typography.fontFamily,
    fontSize: 20,
    fontWeight: '800',
    color: colors.ink,
    marginBottom: spacing.xs,
  },
  subtitle: {
    fontFamily: typography.fontFamily,
    fontSize: 14,
    color: colors.muted,
    marginBottom: spacing.lg,
  },
  cropContainer: {
    backgroundColor: colors.surfaceSubtle,
    overflow: 'hidden',
    position: 'relative',
    borderRadius: radius.sm,
    marginBottom: spacing.lg,
  },
  imageWrapper: {
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  image: {
    // Width and height handled dynamically
  },
  circleMask: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    borderWidth: 100, // Thick border to act as mask outside the circle
    borderColor: 'rgba(0,0,0,0.5)',
    borderRadius: 200, // A large enough radius ensures circle inside CROP_SIZE
    margin: -100,
  },
  controlsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    width: '100%',
    marginBottom: spacing.xl,
    gap: spacing.md,
  },
  actionRow: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    width: '100%',
    gap: spacing.sm,
  },
});
