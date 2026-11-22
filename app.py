#!/usr/bin/env python3
"""
Point Cloud Studio - Enhanced CLI
==================================
A command-line tool for generating point cloud animations.

Usage:
    python app.py --gui                    # Launch GUI
    python app.py -s -v swirl -d 2d        # Generate single animation
    python app.py -c -d 2d                 # Generate collection
    python app.py -l                       # List variants and colormaps
"""

import argparse
import logging
import sys
from pathlib import Path

from constants import DEFAULT_CONFIG, VARIANTS_2D, VARIANTS_3D, COLORMAP_CATEGORIES, ALL_COLORMAPS
from studio import PointCloudStudio


def create_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    p = argparse.ArgumentParser(
        description='Point Cloud Studio - Generate stunning point cloud animations',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --gui                              Launch GUI
  %(prog)s -s -v swirl -d 2d -n 10000        Generate swirl animation
  %(prog)s -s -v rotate -d 3d --preview      Preview 3D rotation
  %(prog)s -c -d 2d --per-variant 2          Batch generate 2D variants
  %(prog)s -l                                 List all options
        """
    )
    
    # Mode selection (mutually exclusive)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--single', '-s', action='store_true', 
                      help='Generate a single animation')
    mode.add_argument('--collection', '-c', action='store_true', 
                      help='Generate batch of animations')
    mode.add_argument('--list', '-l', action='store_true', 
                      help='List available variants and colormaps')
    mode.add_argument('--gui', '-g', action='store_true', 
                      help='Launch graphical interface')
    
    # Variant selection
    variant_group = p.add_argument_group('Variant Selection')
    variant_group.add_argument('--variant', '-v', type=str, 
                               help='Variant name (required for single mode)')
    variant_group.add_argument('--dim', '-d', type=str, choices=['2d', '3d'], 
                               default='2d', help='Dimension: 2d or 3d (default: 2d)')
    variant_group.add_argument('--variants', type=str, nargs='+', 
                               help='Specific variants for batch mode (default: all)')
    
    # Animation parameters
    anim_group = p.add_argument_group('Animation Parameters')
    anim_group.add_argument('--points', '-n', type=int, 
                            help=f'Number of points (default: {DEFAULT_CONFIG["num_points"]})')
    anim_group.add_argument('--frames', '-f', type=int, 
                            help=f'Total frames (default: {DEFAULT_CONFIG["frames"]})')
    anim_group.add_argument('--fps', type=int, 
                            help=f'Frames per second (default: {DEFAULT_CONFIG["fps"]})')
    anim_group.add_argument('--speed', type=float, 
                            help=f'Animation speed (default: {DEFAULT_CONFIG["base_speed"]})')
    
    # Visual parameters
    visual_group = p.add_argument_group('Visual Parameters')
    visual_group.add_argument('--size', type=float, 
                              help=f'Point size (default: {DEFAULT_CONFIG["point_size"]})')
    visual_group.add_argument('--alpha', type=float, 
                              help=f'Point opacity 0-1 (default: {DEFAULT_CONFIG["alpha"]})')
    visual_group.add_argument('--colormap', '-cm', type=str, 
                              help='Matplotlib colormap name')
    visual_group.add_argument('--color-by', type=str, 
                              choices=['distance', 'angle', 'random', 'height'], 
                              default='distance', help='Color mapping method (default: distance)')
    visual_group.add_argument('--bg', type=str, 
                              help=f'Background hex color (default: {DEFAULT_CONFIG["background_color"]})')
    
    # Output options
    output_group = p.add_argument_group('Output Options')
    output_group.add_argument('--output', '-o', type=str, default='output', 
                              help='Output directory (default: output)')
    output_group.add_argument('--format', '-F', type=str, 
                              choices=['gif', 'mp4', 'png_sequence', 'preview'], 
                              default='gif', help='Output format (default: gif)')
    output_group.add_argument('--per-variant', type=int, 
                              help='Copies per variant in batch mode')
    output_group.add_argument('--name', type=str, 
                              help='Custom output filename (single mode only)')
    
    # Advanced options
    adv_group = p.add_argument_group('Advanced Options')
    adv_group.add_argument('--seed', type=int, help='Random seed for reproducibility')
    adv_group.add_argument('--config', type=str, help='Load configuration from JSON file')
    adv_group.add_argument('--save-config', type=str, help='Save current config to JSON file')
    adv_group.add_argument('--preview', '-p', action='store_true', 
                           help='Preview animation instead of saving')
    adv_group.add_argument('--quiet', '-q', action='store_true', 
                           help='Suppress log output')
    adv_group.add_argument('--verbose', action='store_true', 
                           help='Enable verbose logging')
    
    return p


def setup_logging(args) -> logging.Logger:
    """Configure logging based on CLI arguments."""
    logger = logging.getLogger('PointCloudStudio')
    
    if args.quiet:
        level = logging.WARNING
    elif args.verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    
    logger.setLevel(level)
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    
    if level == logging.DEBUG:
        fmt = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    else:
        fmt = '%(asctime)s - %(levelname)s - %(message)s'
    
    handler.setFormatter(logging.Formatter(fmt))
    logger.addHandler(handler)
    
    return logger


def apply_cli_overrides(studio: PointCloudStudio, args) -> None:
    """Apply CLI argument overrides to studio config."""
    mapping = [
        ('points', 'num_points'),
        ('frames', 'frames'),
        ('fps', 'fps'),
        ('speed', 'base_speed'),
        ('size', 'point_size'),
        ('alpha', 'alpha'),
        ('bg', 'background_color'),
        ('output', 'output_folder'),
        ('per_variant', 'gifs_per_variant'),
        ('seed', 'random_seed'),
    ]
    
    for arg_name, config_key in mapping:
        value = getattr(args, arg_name, None)
        if value is not None:
            studio.config[config_key] = value
    
    if args.color_by:
        studio.config['color_by'] = args.color_by


def list_options() -> None:
    """Display all available variants and colormaps."""
    print("\n" + "=" * 60)
    print("POINT CLOUD STUDIO - AVAILABLE OPTIONS")
    print("=" * 60)
    
    print("\n[2D Variants]:")
    for v in VARIANTS_2D:
        print(f"  • {v}")
    
    print("\n[3D Variants]:")
    for v in VARIANTS_3D:
        print(f"  • {v}")
    
    print("\n[Colormaps by Category]:")
    for category, maps in COLORMAP_CATEGORIES.items():
        print(f"  {category}:")
        for m in maps:
            print(f"    • {m}")
    
    print("\n[Color-by Options]: distance, angle, random, height")
    print("[Output Formats]: gif, mp4, png_sequence, preview")
    print("=" * 60 + "\n")


def validate_args(args, logger: logging.Logger) -> bool:
    """Validate CLI arguments."""
    if args.single and not args.variant:
        logger.error("--variant is required for single mode")
        return False
    
    if args.variant:
        dim = args.dim
        valid_variants = VARIANTS_2D if dim == '2d' else VARIANTS_3D
        if args.variant not in valid_variants:
            logger.error(f"Invalid variant '{args.variant}' for dimension {dim}")
            logger.error(f"Valid variants: {', '.join(valid_variants)}")
            return False
    
    if args.colormap and args.colormap not in ALL_COLORMAPS:
        logger.warning(f"Colormap '{args.colormap}' may not be valid")
    
    if args.alpha is not None and (args.alpha < 0 or args.alpha > 1):
        logger.error("Alpha must be between 0 and 1")
        return False
    
    return True


def run_single_mode(studio: PointCloudStudio, args, logger: logging.Logger) -> None:
    """Execute single animation generation."""
    fmt = "preview" if args.preview else args.format
    studio.generate_single(
        variant=args.variant,
        dimension=args.dim,
        output_name=args.name,
        colormap=args.colormap,
        fmt=fmt,
        seed=args.seed
    )
    
    if not args.preview:
        studio.save_metadata()
        studio.print_summary()


def run_collection_mode(studio: PointCloudStudio, args, logger: logging.Logger) -> None:
    """Execute batch animation generation."""
    logger.info(f"Starting collection generation for dimension: {args.dim}")
    
    studio.generate_collection(
        dimensions=[args.dim],
        variants=args.variants,
        num_per_variant=studio.config['gifs_per_variant'],
        fmt=args.format
    )
    
    studio.save_metadata()
    studio.save_config()
    studio.print_summary()


def main() -> None:
    """Main entry point for CLI."""
    args = create_parser().parse_args()
    
    # Handle GUI mode
    if args.gui:
        try:
            from gui import PointCloudStudioGUI
            import sys
            from PySide6.QtWidgets import QApplication
            from PySide6.QtCore import Qt
            
            app = QApplication(sys.argv)
            app.setApplicationName("Point Cloud Studio")
            
            window = PointCloudStudioGUI()
            window.show()
            
            sys.exit(app.exec())
        except ImportError as e:
            print(f"Error: GUI dependencies not available: {e}")
            print("Install with: pip install PySide6")
            sys.exit(1)
    
    # Handle list mode
    if args.list:
        list_options()
        return
    
    # Setup logging
    logger = setup_logging(args)
    
    # Validate arguments
    if not validate_args(args, logger):
        sys.exit(1)
    
    # Initialize studio
    studio = PointCloudStudio(logger=logger)
    
    # Load config if specified
    if args.config:
        try:
            studio.load_config(args.config)
            logger.info(f"Loaded configuration from {args.config}")
        except FileNotFoundError:
            logger.error(f"Config file not found: {args.config}")
            sys.exit(1)
        except json.JSONDecodeError:
            logger.error(f"Invalid JSON in config file: {args.config}")
            sys.exit(1)
    
    # Apply CLI overrides
    apply_cli_overrides(studio, args)
    
    # Save config if requested
    if args.save_config:
        studio.save_config(args.save_config)
        logger.info(f"Configuration saved to {args.save_config}")
    
    # Execute mode
    try:
        if args.single:
            run_single_mode(studio, args, logger)
        elif args.collection:
            run_collection_mode(studio, args, logger)
    except KeyboardInterrupt:
        logger.info("Generation cancelled by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()